import datetime as dt
from abc import ABC, abstractclassmethod
from typing import Any, Dict, List

import dateparser
import pandas as pd
import pytz
import requests


class GenericReader(ABC):
    """获取融资利率的抽象基类"""
    def __init__(self, url: str) -> None:
        self.url = url

    @abstractclassmethod
    def read_history(self) -> None:
        pass


class BinanceReader(GenericReader):
    """获取Binance交易所的融资利率"""
    def __init__(self) -> None:
        super().__init__("https://fapi.binance.com/fapi/v1/fundingRate")

    def read_history(self,
                     symbol: str,
                     start_date: dt.datetime,
                     end_date: dt.datetime) -> pd.DataFrame:
        start_ts = int(start_date.timestamp() * 1000)
        end_ts = int(end_date.timestamp() * 1000)
        
        # 利用startTime+limit组合，遍历获得历史数据
        last_start_ts = start_ts
        output = []
        while last_start_ts < end_ts:
            resp = requests.get(self.url, {
                "symbol": symbol,
                "startTime": last_start_ts,
                "limit": 1000
            }).json()
            if not resp:  # 已经穷尽历史数据，结束循环
                break
            output.extend(resp)
            last_start_ts = resp[-1]["fundingTime"] + 1  # 避免获得重复数据

        if not output:  # 没有任何数据返回，可能参数错误
            raise Exception("Server return empty data, check request parameters")
            
        return self.process_data(output)

    def process_data(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        return (
            pd.DataFrame.from_records(data)
              .assign(fundingTime=lambda x: pd.to_datetime(x["fundingTime"], unit="ms", utc=True))
              .assign(fundingTime=lambda x: x["fundingTime"].apply(
                  lambda y: y.replace(second=0, microsecond=0)))
              .astype({"fundingRate": "float64"})
              .rename(columns={
                  "fundingTime": "funding_time",
                  "fundingRate": "funding_rate"
                })
              .set_index("funding_time")
        )


class FtxReader(GenericReader):
    """从ftx交易所获取融资利率"""
    def __init__(self) -> None:
        super().__init__("https://ftx.com/api/funding_rates")
    
    def read_history(self,
                     symbol: str,
                     start_date: dt.datetime,
                     end_date: dt.datetime) -> pd.DataFrame:
        output = []
        last_end_date = end_date
        while last_end_date > start_date:
            # 每次最多只能下载500个小时的数据，需要不断往后回溯
            last_start_date = last_end_date - dt.timedelta(hours=500)
            resp = requests.get(self.url, {
                "future": symbol,
                "start_time": int(last_start_date.timestamp()),
                "end_time": int(last_end_date.timestamp())
            }).json()
            if not resp["success"]:
                raise Exception(f"{resp['error']}")
            # 数组元素按时间顺序降序排列，最后一个元素的时间戳作为下一次请求的结束时间
            last_end_date = resp["result"][-1]["time"]
            last_end_date = dt.datetime.strptime(last_end_date, "%Y-%m-%dT%H:%M:%S%z")
            output.extend(resp["result"])
        return self.process_data(output, start_date, end_date)

    def process_data(self,
                     data: List[Dict[str, Any]],
                     start_date: dt.datetime,
                     end_date: dt.datetime) -> pd.DataFrame:
        return (
            pd.DataFrame.from_records(data)
              .drop_duplicates("time")
              .assign(time=lambda x: pd.to_datetime(x["time"]))
              .sort_values("time", ascending=True)
              .rename(columns={
                  "time": "funding_time",
                  "future": "symbol",
                  "rate": "funding_rate"
              })
              .set_index("funding_time")
              .loc[start_date:end_date]
        )


def get_reader(exchange: str) -> GenericReader:
    readers = {
        "binance": BinanceReader,
        "ftx": FtxReader
    }
    try:
        return readers[exchange.lower()]()
    except KeyError:
        raise ValueError(f"Unsupported exchange '{exchange}'")


def parse_date(date: Any) -> dt.datetime:
        date_obj = dateparser.parse(date)
        if date_obj.tzinfo is None:
            date_obj = pytz.utc.localize(date_obj)
        else:
            date_obj = date_obj.astimezone(pytz.utc)
        return date_obj


def fetch_funding_rates(exchange: str,
                        symbol: str,
                        start_date: Any,
                        end_date: Any) -> pd.DataFrame:
    """获取融资利率历史数据
    
    Args:
        exchange (str): 交易所id, 'binance','ftx'
        symbol (str): 产品id，每个交易所的格式有明显差异
            binance, 'BTCUSDT', 'ETHUSDT'
            ftx, 'BTC-PERP', 'ETH-PERP'
        start_date: datetime-like，样本开始日期
        end_date: datetime-like, 样本结束日期

    Returns:
        pd.DataFrame, 包含symbol,funding_time,funding_rate字段
    """
    reader = get_reader(exchange)
    start_date = parse_date(start_date)
    end_date = parse_date(end_date)
    rates = reader.read_history(symbol, start_date, end_date)
    return rates


# exchange = "binance"
# symbol = "ETHUSDT"
# start_date = "2022-04-01"
# end_date = "2022-04-12"
# res = fetch_funding_rates(exchange, symbol, start_date, end_date)
# print(res.head())
# print(res.tail())
# print(res.info())
