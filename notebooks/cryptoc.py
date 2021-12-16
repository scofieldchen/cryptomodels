import datetime as dt
import time
from typing import Any, Dict, List

import requests
import pandas as pd
from numpy import nan

URLS = {
    "day": "https://min-api.cryptocompare.com/data/v2/histoday",
    "hour": "https://min-api.cryptocompare.com/data/v2/histohour",
    "minute": "https://min-api.cryptocompare.com/data/v2/histominute"
}


def _fetch_ohlcv(base_url: str,
                 fsym: str,
                 tsym: str,
                 to_ts: int,
                 api_key: str,
                 limit: int = 2000) -> Dict[str, Any]:
    params = {
        "fsym": fsym,
        "tsym": tsym,
        "limit": limit,
        "toTs": to_ts,
        "api_key": api_key
    }
    
    resp = requests.get(base_url, params=params)
    resp.raise_for_status()
    resp_json = resp.json()

    if resp_json["Response"] == "Error":
        raise Exception(f"Failed to fetch data, message: {resp_json['Message']}")
    
    return resp_json


def _process_ohlcv(data: List[Dict[str, Any]]) -> pd.DataFrame:
    return (
        pd.DataFrame.from_records(data, exclude=["conversionType", "conversionSymbol"])
          .assign(time=lambda x: pd.to_datetime(x["time"], unit="s", utc=True))
          .set_index("time")
          .replace(0, nan)  # 如果无数据，服务器返回0
          .dropna()
    )


def fetch_cryptoc_ohlcv(symbol: str,
                        start_date: dt.datetime,
                        end_date: dt.datetime,
                        api_key: str,
                        freq: str = "day",
                        poll_interval: int = 500) -> pd.DataFrame:
    """从CryptoCompare获取数字货币历史数据
    
    Args:
        symbol (str): 货币对ID，用'/'作为分隔符，如'BTC/USD'
        start_date (datetime): 样本开始时间，明确时区
        end_date (datetime): 样本结束时间，明确时区
        api_key (str): API key
        freq (str): K线频率，'day', 'hour', 'minute', 最多只能下载过去
            7天的分钟图数据
        poll_interval (int): 连续两次请求之间的时间间隔，毫秒，避免过度请求
        
    Returns:
        pd.DataFrame, 包含时间戳，高开低收和成交量
    """
    fsym, tsym = symbol.split("/")
    base_url = URLS[freq]
    start_ts = int(start_date.timestamp())
    end_ts = int(end_date.timestamp())
    
    last_end_ts = end_ts
    ohlcv_list = []
    while start_ts < last_end_ts:
        ohlcv = _fetch_ohlcv(base_url, fsym, tsym, last_end_ts, api_key)
        processed = _process_ohlcv(ohlcv["Data"]["Data"])
        if processed.empty:
            break
        last_end_ts = ohlcv["Data"]["TimeFrom"] - 1
        ohlcv_list.append(processed)
        time.sleep(poll_interval / 1000)
    
    if not ohlcv_list:
        raise Exception(f"Data not exist for period {start_date:%Y%m%d}-{end_date:%Y%m%d}")
    
    return (
        pd.concat(ohlcv_list)
          .sort_values("time", ascending=True)
          .loc[start_date:end_date]
    )