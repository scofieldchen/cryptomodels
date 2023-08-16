"""
Download data from binance historical center
"""
import datetime as dt
import itertools
import os
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from enum import Enum
from io import BytesIO
from typing import List, Union

import click
import pandas as pd
import requests
from loguru import logger

FUTURES_KLINE_COLUMNS = [
    "open_time", "open", "high", "low", "close", 
    "volume", "close_time", "quote_volume", "count",
    "taker_buy_volume", "taker_buy_quote_volume", "ignore"
]


class GeneratedInterval(str, Enum):
    DAILY = "daily"
    MONTHLY = "monthly"


class Granularity(str, Enum):
    KLINE_1_SECOND = "1s"
    KLINE_1_MINUTE = "1m"
    KLINE_3_MINUTE = "3m"
    KLINE_5_MINUTE = "5m"
    KLINE_15_MINUTE = "15m"
    KLINE_30_MINUTE = "30m"
    KLINE_1_HOUR = "1h"
    KLINE_2_HOUR = "2h"
    KLINE_4_HOUR = "4h"
    KLINE_6_HOUR = "6h"
    KLINE_12_HOUR = "12h"
    KLINE_1_DAY = "1d"
    KLINE_3_DAY = "3d"
    KLINE_1_WEEK = "1w"
    KLINE_1_MONTH = "1mo"


def create_directory(dirname: str) -> None:
    """Create directory if not exists

    Args:
        dirname (str): name of directory
    """
    if os.path.exists(dirname):
        logger.info("Check output directory:ok")
    else:
        os.makedirs(dirname)
        logger.info(f"Create output directory: {dirname}")


def get_zipfile(url: str, columns: List[str]) -> pd.DataFrame:
    """Get zipfile into dataframe

    Args:
        url (str): remote file address
        columns (List[str]): file headers

    Returns:
        pd.DataFrame
    """
    resp = requests.get(url)
    resp.raise_for_status()

    with zipfile.ZipFile(BytesIO(resp.content)) as zip_file:
        with zip_file.open(zip_file.namelist()[0]) as csv_file:
            # some csv files don't have headers
            # if the first character is digit, no header, otherwise has header
            first_char = csv_file.read(1)
            csv_file.seek(0)
            if str(first_char, encoding="UTF8").isdigit():
                return pd.read_csv(csv_file, header=None, names=columns)
            else:
                return pd.read_csv(csv_file)


def get_futures_kline(ticker: str,
                      interval: Union[str, GeneratedInterval],
                      granularity: Union[str, Granularity],
                      date: dt.datetime) -> pd.DataFrame:
    """Get historical klines of USDT-settled futures

    Args:
        ticker (str): name of currency pair, 'BTCUSDT', 'ETHUSDT'
        interval (Union[str, GeneratedInterval]): data partition format
        granularity (Union[str, Granularity]): kline interval
        date (dt.datetime): which day/month to get data

    Returns:
        pd.DataFrame
    """
    if interval == "daily":
        url = f"https://data.binance.vision/data/futures/um/daily/klines/{ticker}/{granularity.value}/{ticker}-{granularity.value}-{date:%Y-%m-%d}.zip"
    else:
        url = f"https://data.binance.vision/data/futures/um/monthly/klines/{ticker}/{granularity.value}/{ticker}-{granularity.value}-{date:%Y-%m}.zip"

    df = get_zipfile(url, FUTURES_KLINE_COLUMNS)
    return (
        df.drop(columns=["close_time", "ignore"])
          .assign(open_time=lambda x: pd.to_datetime(x["open_time"], unit="ms", utc=True))
    )


def download_futures_kline(ticker: str,
                           interval: Union[str, GeneratedInterval],
                           granularity: Union[str, Granularity],
                           date: dt.datetime,
                           output_dir: str,
                           file_format: str) -> None:
    """Get kline data from online store, save them to local files

    Args:
        ticker (str): name of currency pair, 'BTCUSDT', 'ETHUSDT'
        interval (str, GeneratedInterval): data partition format
        granularity (str, Granularity): kline interval
        date (dt.datetime): which day/month to get data
        output_dir (str): output directory
        file_format (str): how to store data, one of ('csv', 'parquet')
    """
    date_format = "%Y%m%d" if interval == "daily" else "%Y%m"
    date_str = date.strftime(date_format)
    try:
        df = get_futures_kline(ticker, interval, granularity, date)
        filename = f"{ticker.lower()}_{date_str}_{granularity}.{file_format}"
        filepath = os.path.join(output_dir, filename)
        if file_format == "csv":
            df.to_csv(filepath, index=False)
        elif file_format == "parquet":
            df.to_parquet(filepath, index=False)
    except Exception as e:
        logger.error(f"{ticker}: download failed, error={e}")
    else:
        logger.info(f"{ticker}-{date_str}: download success!")


def download_all_futures_kline(tickers: List[str],
                               interval: Union[str, GeneratedInterval],
                               granularity: Union[str, Granularity],
                               date_range: List[dt.datetime],
                               output_dir: str,
                               download_threads: int,
                               file_format: str) -> None:
    t0 = time.time()    
    with ThreadPoolExecutor(max_workers=download_threads) as executor:
        futures = []
        for ticker, date in itertools.product(tickers, date_range):
            futures.append(executor.submit(
                download_futures_kline,
                ticker=ticker, interval=interval, granularity=granularity,
                date=date, output_dir=output_dir,file_format=file_format
            ))
        for future in as_completed(futures):
            future.result()
    
    elapsed = time.time() - t0
    logger.info(f"Tasks finished in {elapsed:.1f} seconds")
    

@click.command()
@click.option("-t", "--tickers", required=True, type=str,
              help="Names of currency pairs, seperated by commas if multiple pairs are provided, 'btcusdt,ethusdt,adausdt'")
@click.option("-i", "--interval", type=click.Choice(GeneratedInterval), default="daily", show_default=True,
              help="Data partition format")
@click.option("-g", "--granularity", type=click.Choice(Granularity), default="1h", show_default=True,
              help="Kline interval")
@click.option("-s", "--start-date", type=click.DateTime(["%Y-%m-%d"]), default=str(dt.date.today()), show_default=True,
              help="Start date to download data")
@click.option("-e", "--end-date", type=click.DateTime(["%Y-%m-%d"]), default=str(dt.date.today()), show_default=True,
              help="End date to download data")
@click.option("-o", "--output-dir", type=str, required=True,
              help="Output directory, auto create if not exists")
@click.option("--threads", type=int, default=1, show_default=True,
              help="How many threads to use")
@click.option("--file-format", type=click.Choice(["csv", "parquet"]), default="csv", show_default=True,
              help="How to store data")
def main(tickers, interval, granularity, start_date,
         end_date, output_dir, threads, file_format):
    """Download futures kline from binance online datacenter"""
    # clean tickers str
    tickers = [x.strip().upper() for x in tickers.split(",")]

    # generate date range
    freq = "D" if interval == "daily" else "MS"
    date_range = pd.date_range(start_date, end_date, freq=freq)
    if date_range.empty:
        raise ValueError(f"Invalid date range, please specify correct start_date and end_date")

    # validate output directory
    create_directory(output_dir)

    # download data
    download_all_futures_kline(tickers, interval, granularity, date_range,
                               output_dir, threads, file_format)


if __name__ == "__main__":
    main()