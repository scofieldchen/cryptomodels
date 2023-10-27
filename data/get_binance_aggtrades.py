import datetime as dt
import os
import time
import zipfile
from copy import deepcopy
from enum import Enum
from typing import List, Union

import click
import pandas as pd
import requests
import tqdm
from requests.exceptions import ConnectionError, ConnectTimeout

import utils

AGGREGATED_TRADES_COLUMNS = [
    "agg_trade_id",
    "price",
    "quantity",
    "first_trade_id",
    "last_trade_id",
    "transact_time",
    "is_buyer_maker",
]


class AssetType(str, Enum):
    SPOT = "spot"
    PERP = "perp"


class PartitionInterval(str, Enum):
    DAILY = "daily"
    MONTHLY = "monthly"


def create_directory(dirname: str) -> None:
    """Create directory if not exists

    Args:
        dirname (str): name of directory
    """
    if os.path.exists(dirname):
        print("Check output directory:ok")
    else:
        os.makedirs(dirname)
        print(f"Create output directory: {dirname}")


def get_url(
    asset_type: Union[str, AssetType],
    partition: Union[str, PartitionInterval],
    ticker: str,
    date: dt.datetime,
) -> str:
    urls = {
        (
            AssetType.SPOT,
            PartitionInterval.DAILY,
        ): "https://data.binance.vision/data/spot/daily/aggTrades",
        (
            AssetType.SPOT,
            PartitionInterval.MONTHLY,
        ): "https://data.binance.vision/data/spot/monthly/aggTrades",
        (
            AssetType.PERP,
            PartitionInterval.DAILY,
        ): "https://data.binance.vision/data/futures/um/daily/aggTrades",
        (
            AssetType.PERP,
            PartitionInterval.MONTHLY,
        ): "https://data.binance.vision/data/futures/um/monthly/aggTrades",
    }
    try:
        base_url = urls[(asset_type, partition)]
    except IndexError:
        raise ValueError(f"Invalid asset_type {asset_type} and partition {partition}")
    else:
        date_str = date.strftime("%Y-%m-%d")
        if partition == "monthly":
            date_str = date.strftime("%Y-%m")
        url = f"{base_url}/{ticker.upper()}/{ticker.upper()}-aggTrades-{date_str}.zip"
        return url


@utils.retry(ConnectionError, ConnectTimeout)
def download(url: str, filepath: str) -> None:
    """Download large file from https

    Args:
        url (str): url to download data
        filepath (str): where to save data
    """
    tqdm_params = {
        "desc": url.split("/")[-1],
        "miniters": 1,
        "unit": "B",
        "unit_scale": True,
        "unit_divisor": 1024,
    }
    with open(filepath, "wb") as f:
        with requests.get(url, stream=True) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            tqdm_params.update({"total": total})
            with tqdm.tqdm(**tqdm_params) as pbar:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
                    pbar.update(len(chunk))


def read_zipfile(filepath: str, columns: List[str]) -> pd.DataFrame:
    """Read zipfile into dataframe

    Args:
        filepath (str): filepath of zip file
        columns (List[str]): headers to process

    Returns:
        pd.DataFrame
    """
    with zipfile.ZipFile(filepath) as zip_file:
        with zip_file.open(zip_file.namelist()[0]) as csv_file:
            # some csv files don't have headers
            # if the first character is digit, no header, otherwise has header
            first_char = csv_file.read(1)
            csv_file.seek(0)
            if str(first_char, encoding="UTF8").isdigit():
                return pd.read_csv(csv_file, header=None, names=columns)
            else:
                return pd.read_csv(csv_file)


def clean_aggtrades(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.rename(columns={"transact_time": "timestamp"})
        .assign(timestamp=lambda x: pd.to_datetime(x["timestamp"], unit="ms", utc=True))
        .set_index("timestamp")
    )


def save_aggtrades(
    df: pd.DataFrame,
    ticker: str,
    date: dt.datetime,
    partition: Union[str, PartitionInterval],
    output_dir: str,
    output_format: str,
) -> None:
    date_str = (
        date.strftime("%Y%m%d") if partition == "daily" else date.strftime("%Y%m")
    )
    file_name = f"aggTrades_{ticker.upper()}_{date_str}.{output_format}"
    file_path = os.path.join(output_dir, file_name)
    if output_format == "csv":
        df.to_csv(file_path, index=True)
    elif output_format == "parquet":
        df.to_parquet(file_path, index=True)


def download_aggtrades(
    ticker: str,
    asset_type: Union[str, AssetType],
    partition: Union[str, PartitionInterval],
    date: dt.datetime,
    output_dir: str,
    output_format: str,
) -> None:
    """Download aggtrades from binance datacenter

    Args:
        ticker (str): name of currency pair, 'BTCUSDT', 'ETHUSDT'
        asset_type (Union[str, AssetType]): spot or perp
        partition (Union[str, PartitionInterval]): how is data partitioned, daily or monthly
        date (dt.datetime): which date to download data
        output_dir (str): where to save files
        output_format (str): how to save data, csv or parquet
    """
    url = get_url(asset_type, partition, ticker, date)
    zipfile_name = url.split("/")[-1]
    zipfile_path = os.path.join(output_dir, zipfile_name)
    download(url, zipfile_path)

    print(f"{zipfile_name}: process data ...")

    columns = deepcopy(AGGREGATED_TRADES_COLUMNS)
    if asset_type == "spot":
        columns.append("best_price_match")
    df = read_zipfile(zipfile_path, columns)

    clean_df = clean_aggtrades(df)
    save_aggtrades(clean_df, ticker, date, partition, output_dir, output_format)
    os.remove(zipfile_path)

    print(f"{zipfile_name}: download success!")


@click.command()
@click.option(
    "-t",
    "--tickers",
    required=True,
    type=str,
    help="Names of currency pairs, seperated by commas if multiple pairs are provided, 'btcusdt,ethusdt,adausdt'",
)
@click.option(
    "-a",
    "--asset_type",
    type=click.Choice(AssetType),
    default="spot",
    show_default=True,
    help="Asset type, spot or perpetual",
)
@click.option(
    "-p",
    "--partition",
    type=click.Choice(PartitionInterval),
    default="daily",
    show_default=True,
    help="Data partition, daily or monthly",
)
@click.option(
    "-s",
    "--start-date",
    type=click.DateTime(["%Y-%m-%d"]),
    default=str(dt.date.today()),
    show_default=True,
    help="Start date to download data",
)
@click.option(
    "-e",
    "--end-date",
    type=click.DateTime(["%Y-%m-%d"]),
    default=str(dt.date.today()),
    show_default=True,
    help="End date to download data",
)
@click.option(
    "-o",
    "--output-dir",
    type=str,
    required=True,
    help="Output directory, auto create if not exists",
)
@click.option(
    "--output-format",
    type=click.Choice(["csv", "parquet"]),
    default="csv",
    show_default=True,
    help="How to store data",
)
def main(
    tickers, asset_type, partition, start_date, end_date, output_dir, output_format
):
    """Download aggregate trades from binance online datacenter"""
    # clean tickers str
    tickers = [x.strip().upper() for x in tickers.split(",")]

    # generate date range
    freq = "D" if partition == "daily" else "MS"
    date_range = pd.date_range(start_date, end_date, freq=freq)
    if date_range.empty:
        raise ValueError(
            f"Invalid date range, please specify correct start_date and end_date"
        )

    # validate output directory
    create_directory(output_dir)

    t0 = time.time()

    # download data in single thread
    for ticker in tickers:
        for date in date_range:
            try:
                download_aggtrades(
                    ticker, asset_type, partition, date, output_dir, output_format
                )
            except Exception as e:
                print(e)

    elapsed = time.time() - t0
    print(f"Tasks finished in {elapsed:.1f} seconds")


if __name__ == "__main__":
    main()
