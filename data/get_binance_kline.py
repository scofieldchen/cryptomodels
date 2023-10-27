"""
Download klines from binance historical center
"""
import datetime as dt
import os
import sys
import zipfile
from enum import Enum
from io import BytesIO
from typing import List

import pandas as pd
import requests
from loguru import logger
from requests.exceptions import ConnectionError, ConnectTimeout

import utils

logger.remove()
logger.add(
    sys.stderr,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <6} | {message}",
    level="INFO",
)

KLINE_FIELDS = [
    "open_time",  # Kline Open time in unix time format
    "open",  # Open price
    "high",  # High price
    "low",  # Low price
    "close",  # Close price
    "volume",  # Base asset volume
    "close_time",  # Kline close time in unix time format
    "quote_volume",  # Quote asset volume
    "count",  # Number of trades
    "taker_buy_volume",  # Taker buy base asset volume during this period
    "taker_buy_quote_volume",  # Taker buy quote asset volume during this period
    "ignore",  # Ignore
]


class AssetType(Enum):
    SPOT = "spot"
    PERP = "perp"


class PartitionInterval(Enum):
    DAILY = "daily"
    MONTHLY = "monthly"


class Granularity(Enum):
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


def get_spot_daily_url(ticker: str, granularity: Granularity, date: dt.datetime) -> str:
    base_url = "https://data.binance.vision/data/spot/daily/klines"
    url = f"{base_url}/{ticker.upper()}/{granularity.value}/{ticker.upper()}-{granularity.value}-{date:%Y-%m-%d}.zip"
    return url


def get_spot_monthly_url(
    ticker: str, granularity: Granularity, date: dt.datetime
) -> str:
    base_url = "https://data.binance.vision/data/spot/monthly/klines"
    url = f"{base_url}/{ticker.upper()}/{granularity.value}/{ticker.upper()}-{granularity.value}-{date:%Y-%m}.zip"
    return url


def get_perp_daily_url(ticker: str, granularity: Granularity, date: dt.datetime) -> str:
    base_url = "https://data.binance.vision/data/futures/um/daily/klines"
    url = f"{base_url}/{ticker.upper()}/{granularity.value}/{ticker.upper()}-{granularity.value}-{date:%Y-%m-%d}.zip"
    return url


def get_perp_monthly_url(
    ticker: str, granularity: Granularity, date: dt.datetime
) -> str:
    base_url = "https://data.binance.vision/data/futures/um/monthly/klines"
    url = f"{base_url}/{ticker.upper()}/{granularity.value}/{ticker.upper()}-{granularity.value}-{date:%Y-%m}.zip"
    return url


GET_URLS = {
    (AssetType.SPOT, PartitionInterval.DAILY): get_spot_daily_url,
    (AssetType.SPOT, PartitionInterval.MONTHLY): get_spot_monthly_url,
    (AssetType.PERP, PartitionInterval.DAILY): get_perp_daily_url,
    (AssetType.PERP, PartitionInterval.MONTHLY): get_perp_monthly_url,
}


def get_url(
    ticker: str,
    granularity: Granularity,
    date: dt.datetime,
    asset_type: AssetType,
    partition: PartitionInterval,
) -> str:
    """Get url for downloading data"""
    try:
        get_url_func = GET_URLS[(asset_type, partition)]
    except KeyError:
        raise ValueError(f"Invalid asset_type {asset_type} and partition {partition}")
    else:
        return get_url_func(ticker, granularity, date)


@utils.retry(ConnectionError, ConnectTimeout)
def get_zipfile(url: str, columns: List[str]) -> pd.DataFrame:
    """Get zipfile into dataframe

    Args:
        url (str): url of zipfile
        columns (List[str]): column names of dataframe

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


def get_klines(
    ticker: str,
    granularity: Granularity,
    date: dt.datetime,
    asset_type: AssetType,
    partition: PartitionInterval,
) -> pd.DataFrame:
    """Get kline data from online store"""
    url = get_url(ticker, granularity, date, asset_type, partition)
    df = get_zipfile(url, KLINE_FIELDS)
    return (
        df.drop(columns=["close_time", "ignore"])
        .assign(open_time=lambda x: pd.to_datetime(x["open_time"], unit="ms", utc=True))
        .set_index("open_time")
    )


def download_klines(
    tickers: List[str],
    granularity: Granularity,
    dates: List[dt.datetime],
    asset_type: AssetType,
    partition: PartitionInterval,
    output_dir: str,
) -> None:
    """Download klines for multiple tickers and dates"""
    for ticker in tickers:
        for date in dates:
            date_str = (
                date.strftime("%Y%m%d")
                if partition is PartitionInterval.DAILY
                else date.strftime("%Y%m")
            )
            filename = (
                f"{ticker.lower()}_{asset_type.value}_{granularity.value}_{date_str}"
            )
            try:
                df = get_klines(ticker, granularity, date, asset_type, partition)
                filepath = os.path.join(output_dir, f"{filename}.csv")
                df.to_csv(filepath, index=True)
            except Exception as e:
                logger.error(f"{filename}: {e}")
            else:
                logger.info(f"{filename}: download success!")


def main():
    tickers = [
        "AAVEUSDT",
        "ADAUSDT",
        "ALGOUSDT",
        "ATOMUSDT",
        "AVAXUSDT",
        "BANDUSDT",
        "BCHUSDT",
        "BNBUSDT",
        "BTCUSDT",
        "COMPUSDT",
        "CRVUSDT",
        "DOGEUSDT",
        "DOTUSDT",
        "DYDXUSDT",
        "EOSUSDT",
        "ETCUSDT",
        "ETHUSDT",
        "FTMUSDT",
        "LINKUSDT",
        "LTCUSDT",
        "MATICUSDT",
        "RUNEUSDT",
        "SOLUSDT",
        "SUSHIUSDT",
        "TRBUSDT",
        "UNIUSDT",
        "WAVESUSDT",
        "XLMUSDT",
        "XRPUSDT",
        "ZRXUSDT",
    ]

    asset_type = AssetType.SPOT
    granularity = Granularity.KLINE_1_MINUTE

    start_date = dt.datetime(2017, 1, 1)
    end_date = dt.datetime(2023, 9, 30)
    partition = PartitionInterval.MONTHLY
    dates = pd.date_range(start_date, end_date, freq="MS").tolist()

    output_directory = "/users/scofield/cryptomodels/data/ohlcv/raw/binance"
    create_directory(output_directory)

    download_klines(
        tickers, granularity, dates, asset_type, partition, output_directory
    )


if __name__ == "__main__":
    main()
