import datetime as dt
import time
from typing import Any, Iterator, List

import pandas as pd
import pytz
import requests
from dagster import Field, PresetDefinition, pipeline, solid
from dateutil.parser import parse

BINANCE_KLINE_FREQ = {
    "1min": "1m",
    "5min": "5m",
    "15min": "15m",
    "30min": "30m",
    "1hour": "1h",
    "4hour": "4h",
    "day": "1d",
    "week": "1w"
}
FREQ_MS_MAPPING = {
    "1min": 60000,
    "5min": 300000,
    "15min": 900000,
    "30min": 1800000,
    "1hour": 3600000,
    "4hour": 14400000,
    "day": 86400000,
    "week": 604800000
}


def fetch_binance_klines(symbol: str,
                         start_date: dt.datetime,
                         end_date: dt.datetime,
                         freq: str = "day") -> pd.DataFrame:
    """从Binance获取数字货币历史K线

    Args:
        symbol(str): 货币对，用'/'分隔，如'BTC/USDT'
        start_date(datetime): 历史K线的开始日期，若不明确时区，默认为UTC
        end_date(datetime): 历史K线的结束日期，若不明确时区，默认为UTC
        freq(str): K线频率，可选值: '1min','5min','15min','30min','1hour',
            '4hour','day','week'

    Returns:
        pd.DataFrame, 包含高开低收和成交量
    """
    ticker = symbol.replace("/", "").upper()

    if start_date.tzinfo is None:
        start_date = pytz.utc.localize(start_date)
    if end_date.tzinfo is None:
        end_date = pytz.utc.localize(end_date)
    
    start_timestamp = int(start_date.timestamp() * 1000)
    end_timestamp = int(end_date.timestamp() * 1000)

    history_klines = []
    for klines in iter_history_klines(ticker, freq, start_timestamp, end_timestamp):
        history_klines.extend(klines)

    if not history_klines:
        raise Exception("Data not found!")

    return join_history_klines(history_klines, start_date, end_date)


def iter_history_klines(symbol: str,
                        freq: str,
                        start_time: int,
                        end_time: int) -> Iterator[List[Any]]:
    limit = 1000  # 每次请求1000根K线
    last_to_ts = end_time
    while last_to_ts > start_time:
        last_from_ts = int(last_to_ts - limit * FREQ_MS_MAPPING[freq])
        params = {
            "symbol": symbol,
            "interval": BINANCE_KLINE_FREQ[freq],
            "startTime": last_from_ts,
            "endTime": last_to_ts,
            "limit": limit
        }
        resp = requests.get("https://api.binance.com/api/v3/klines", params=params)
        resp.raise_for_status()
        items = resp.json()
        yield items
        if items:  # 将当前样本的开始时间作为下一次迭代的结束时间，-1以避免请求重复数据
            last_to_ts = items[0][0] - 1
        else:
            break  # 认为已穷尽历史数据


def join_history_klines(data: List[List[Any]],
                        start_date: dt.datetime,
                        end_date: dt.datetime) -> pd.DataFrame:
    renames = {
        0: "datetime",
        1: "open",
        2: "high",
        3: "low",
        4: "close",
        5: "amount",
        7: "volume"
    }
    
    return (
        pd.DataFrame.from_records(data)
          .iloc[:, [0, 1, 2, 3, 4, 5, 7]]
          .rename(columns=renames)
          .assign(datetime=lambda x: pd.to_datetime(x.datetime, unit="ms", utc=True))
          .drop_duplicates("datetime")
          .sort_values("datetime", ascending=True)
          .set_index("datetime")
          .astype(float)
          .loc[start_date:end_date]
    )


@solid(config_schema={"input_path": str})
def read_top_pairs(context) -> List[str]:
    input_path = context.solid_config["input_path"]
    top_coins = pd.read_csv(input_path)
    print(top_coins)
    top_pairs = top_coins.symbol.str.upper() + "/USDT"
    return list(top_pairs)


@solid
def fetch_binance_pairs() -> List[str]:
    resp = requests.get("https://api.binance.com/api/v3/exchangeInfo")
    resp.raise_for_status()
    data = resp.json()

    base_assets = [x["baseAsset"] for x in data["symbols"]]
    quote_assets = [x["quoteAsset"] for x in data["symbols"]]
    pairs = [base + "/" + quote for base, quote in zip(base_assets, quote_assets)]
    
    return pairs


@solid
def process_pairs(top_pairs: List[str], binance_pairs: List[str]) -> List[str]:
    top_pairs_set = set(top_pairs)
    binance_pairs_set = set(binance_pairs)
    common_pairs = list(top_pairs_set.intersection(binance_pairs_set))
    return common_pairs


@solid(config_schema={
    "start_date": Field(str, "2021-01-01", description="开始时间，格式'yyyy-mm-dd HH:MM:SS'"),
    "end_date": Field(str, "2021-12-30", description="结束时间，格式'yyyy-mm-dd HH:MM:SS'"),
    "freq": Field(str, "day", description="频率，'1min','5min','15min','30min','1hour','4hour','day','week'")
})
def fetch_klines(context, symbols: List[str]) -> pd.DataFrame:
    start_date = pytz.utc.localize(parse(context.solid_config["start_date"]))
    end_date = pytz.utc.localize(parse(context.solid_config["end_date"]))
    freq = context.solid_config["freq"]

    klines_list = []
    for symbol in symbols:
        try:
            klines = fetch_binance_klines(symbol, start_date, end_date, freq)
            klines["symbol"] = symbol
        except Exception as e:
            context.log.error(f"{symbol}: download failed! error={e}")
        else:
            klines_list.append(klines)
            context.log.info(f"{symbol}: download success")
        time.sleep(0.5)  # 避免过度请求

    return pd.concat(klines_list)


@solid(config_schema={"output_path": str})
def write_csv(context, klines: pd.DataFrame) -> None:
    output_path = context.solid_config["output_path"]
    klines.to_csv(output_path, index=True)


@pipeline(
    preset_defs=[
        PresetDefinition(
            name="default",
            run_config={
                "solids": {
                    "read_top_pairs": {
                        "config": {
                            "input_path": "gs://findata-storage/cryptomodels/top_coins.csv"
                        }
                    },
                    "fetch_klines": {
                        "config": {
                            "start_date": "2021-01-01",
                            "end_date": "2021-12-31",
                            "freq": "day"
                        }
                    },
                    "write_csv": {
                        "config": {
                            "output_path": "gs://findata-storage/cryptomodels/klines_day_2021.csv"
                        }
                    }
                }
            }
        )
    ]
)
def fetch_klines_pipeline():
    top_pairs = read_top_pairs()
    binance_pairs = fetch_binance_pairs()
    common_pairs = process_pairs(top_pairs, binance_pairs)
    klines = fetch_klines(common_pairs)
    write_csv(klines)
