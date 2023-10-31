"""
This script download 1-minute historical ohlcv from exchange
"""

import os
import datetime as dt
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

import ccxt
import pandas as pd
from loguru import logger


def get_minute_ohlcv_by_date(
    exchange: ccxt.Exchange, symbol: str, date: dt.datetime
) -> pd.DataFrame:
    """Fetch 1-minute OHLCV data for a specific date

    Args:
        exchange (ccxt.Exchange): ccxt exchange instance
        symbol (str): trading pair
        date (dt.datetime): date

    Returns:
        pd.DataFrame: 1-minute OHLCV data
    """
    start_time = date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_time = date.replace(hour=23, minute=59, second=59, microsecond=999999)

    # The start time is subtracted by 5 minutes to ensure that the data for the bar 00:00:00 is included,
    # some exchanges do not include the bar corresponding to the since timestamp
    start_ts = int((start_time - dt.timedelta(minutes=5)).timestamp() * 1000)
    end_ts = int(end_time.timestamp() * 1000)

    # logger.info(f"{symbol}: download 1-minute data for {date.date()}")

    res = []
    while start_ts < end_ts:
        data = exchange.fetch_ohlcv(symbol, timeframe="1m", since=start_ts)
        if not data:
            break
        res.extend(data)
        start_ts = data[-1][0] + 1
        time.sleep(exchange.rateLimit / 1000)

    df = pd.DataFrame(
        res, columns=["datetime", "open", "high", "low", "close", "volume"]
    )
    df["datetime"] = pd.to_datetime(df["datetime"], unit="ms")
    df = df.set_index("datetime").sort_index().loc[start_time:end_time]

    assert not df.empty, f"{symbol}: no data for {date.date()}"

    return df


def get_minute_ohlcv_by_month(
    exchange: ccxt.Exchange, symbol: str, year: int, month: int, threads: int = 3
) -> pd.DataFrame:
    """Fetch 1-minute OHLCV data for a specific month

    Args:
        exchange (ccxt.Exchange): ccxt exchange instance
        symbol (str): trading pair
        year (int): year
        month (int): month
        threads (int, optional): number of threads. Defaults to 3.

    Returns:
        pd.DataFrame: 1-minute OHLCV data
    """
    dates = get_all_dates_by_month(year, month)

    results = []
    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = [
            executor.submit(get_minute_ohlcv_by_date, exchange, symbol, date)
            for date in dates
        ]
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as e:
                logger.error(e)

    assert results, f"{symbol}: no data for {year}-{month:02d}"
    return pd.concat(results).sort_index()


def get_all_dates_by_month(year: int, month: int) -> List[dt.datetime]:
    start_date = dt.datetime(year, month, 1)
    end_date = (start_date + pd.DateOffset(months=1)) - pd.DateOffset(days=1)
    return pd.date_range(start_date, end_date, freq="D")


def main():
    # Define exchange and trading pair
    exchange_id = "coinbasepro"  # Check ccxt documentation for more exchanges
    symbol = "ETH/USD"  # Uniform format: base/quote, e.g. BTC/USD, ETH/BTC, etc.
    years = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023]
    months = list(range(1, 13))
    threads = 3
    output_directory = "./ohlcv/raw/coinbase/"

    # Create exchange instance
    exchange = getattr(ccxt, exchange_id)()

    # Create directory to store data
    if not os.path.exists(output_directory):
        os.makedirs(output_directory, exist_ok=True)

    # Download data
    for year in years:
        for month in months:
            month_id = dt.datetime(year, month, 1).strftime("%Y%m")
            try:
                logger.info(f"{symbol}: download 1-minute data for {month_id}...")
                df = get_minute_ohlcv_by_month(exchange, symbol, year, month, threads)
                file_name = f"{symbol.replace('/', '').lower()}_minute_{month_id}.csv"
                file_path = os.path.join(output_directory, file_name)
                df.to_csv(file_path)
                logger.info(f"{symbol}: data saved to {file_path}")
            except Exception as e:
                logger.error(e)


if __name__ == "__main__":
    main()
