import datetime as dt
import time
import zoneinfo
from abc import ABC, abstractclassmethod
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
from dateutil.parser import parse
from google.api_core.exceptions import NotFound
from google.cloud import bigquery
from loguru import logger
from requests.exceptions import ConnectionError, Timeout
from requests.models import Response


class Reader(ABC):
    """获取融资利率的抽象基类"""
    def __init__(self,
                 timeout: int = 3,
                 total_tries: int = 5,
                 initial_wait: float = 0.5,
                 backoff_factor: float = 2.0) -> None:
        self.timeout = timeout
        self.total_tries = total_tries
        self.initial_wait = initial_wait
        self.backoff_factor = backoff_factor

    @abstractclassmethod
    def read_history(self) -> None:
        pass

    def _fetch(self,
               url: str,
               params: Optional[Dict[str, Any]] = None) -> Response:
        """装饰requests.get, 基于指数退避算法实现重试策略"""
        delay = self.initial_wait
        for _ in range(1, self.total_tries + 1):
            try:
                resp = requests.get(url, params, timeout=self.timeout)
                resp.raise_for_status()
                return resp
            except (ConnectionError, Timeout):
                time.sleep(delay)
                delay *= self.backoff_factor
        
        raise Exception(f"Request failed, total tries = {self.total_tries}")


class BinanceReader(Reader):
    """获取Binance交易所的融资利率"""
    base_url = "https://fapi.binance.com/fapi/v1/fundingRate"

    def read_history(self,
                     ticker: str,
                     start_date: dt.datetime,
                     end_date: dt.datetime) -> pd.DataFrame:
        start_ts = int(start_date.timestamp() * 1000)
        end_ts = int(end_date.timestamp() * 1000)
        
        # 利用startTime+limit组合，遍历获得历史数据
        last_start_ts = start_ts
        output = []
        while last_start_ts < end_ts:
            resp = self._fetch(BinanceReader.base_url, {
                "symbol": ticker,
                "startTime": last_start_ts,
                "limit": 1000
            }).json()
            if not resp:  # 已经穷尽历史数据，结束循环
                break
            output.extend(resp)
            last_start_ts = resp[-1]["fundingTime"] + 1  # 避免获得重复数据

        if not output:  # 没有任何数据返回，可能参数错误
            raise Exception("Server return empty data for this ticker")
            
        return self.clean_data(output, start_date, end_date)

    def clean_data(self,
                   data: List[Dict[str, Any]],
                   start_date: dt.datetime,
                   end_date: dt.datetime) -> pd.DataFrame:
        return (
            pd.DataFrame.from_records(data)
              .assign(fundingTime=lambda x: pd.to_datetime(x["fundingTime"], unit="ms", utc=True))
              .assign(fundingTime=lambda x: x["fundingTime"].apply(
                  lambda y: y.replace(second=0, microsecond=0)))
              .astype({"fundingRate": "float64"})
              .rename(columns={
                    "symbol": "ticker",
                    "fundingTime": "funding_time",
                    "fundingRate": "funding_rate"
                })
              .set_index("funding_time")
              .loc[start_date:end_date]
        )


class FtxReader(Reader):
    """从ftx交易所获取融资利率"""
    base_url = "https://ftx.com/api/funding_rates"
    
    def read_history(self,
                     ticker: str,
                     start_date: dt.datetime,
                     end_date: dt.datetime) -> pd.DataFrame:
        output = []
        last_end_date = end_date
        
        while last_end_date > start_date:
            # 每次最多只能下载500个小时的数据，需要不断往后回溯
            last_start_date = last_end_date - dt.timedelta(hours=500)
            resp = self._fetch(FtxReader.base_url, {
                "future": ticker,
                "start_time": int(last_start_date.timestamp()),
                "end_time": int(last_end_date.timestamp())
            }).json()
            
            if not resp["success"]:  # 服务器返回错误信息，一般是请求参数错误
                raise Exception(f"{resp['error']}")
            
            data = resp["result"]
            if not data:  # 无历史数据
                break
            
            # 数组元素按时间顺序降序排列，最后一个元素的时间戳作为下一次请求的结束时间
            last_end_date = dt.datetime.strptime(data[-1]["time"], "%Y-%m-%dT%H:%M:%S%z")
            last_end_date -= dt.timedelta(minutes=1)  # 避免重复请求，或陷入死循环
            output.extend(data)
        
        if not output:
            raise Exception("Server return empty data for this ticker")
        
        return self.clean_data(output, start_date, end_date)

    def clean_data(self,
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
                    "future": "ticker",
                     "rate": "funding_rate"
              })
              .set_index("funding_time")
              .loc[start_date:end_date]
        )


def get_reader(exchange: str) -> Reader:
    if exchange == "binance":
        return BinanceReader()
    elif exchange == "ftx":
        return FtxReader()
    else:
        raise Exception(f"Invalid exchange '{exchange}'")


def get_ticker(exchange: str, token) -> str:
    if exchange == "binance":
        return token.upper() + "USDT"
    elif exchange == "ftx":
        return token.upper() + "-PERP"
    else:
        raise Exception(f"Invalid exchange '{exchange}'")


def fetch_funding_rates(exchange: str,
                        token: str,
                        start_date: Any,
                        end_date: Any) -> pd.DataFrame:
    """获取融资利率历史数据
    
    Args:
        exchange (str): 交易所id, 'binance','ftx'
        token (str): 通用资产id, 'BTC', 'ETH'
        start_date: datetime-like，样本开始日期
        end_date: datetime-like, 样本结束日期

    Returns:
        pd.DataFrame, 包含ticker,funding_time,funding_rate字段
    """
    reader = get_reader(exchange)
    ticker = get_ticker(exchange, token)
    start_date = parse(start_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
    end_date = parse(end_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))

    try:
        logger.info(f"{exchange}:{ticker} - download data ...")
        rates = reader.read_history(ticker, start_date, end_date)
        rates["exchange"] = exchange
        rates["token"] = token
        rates["ticker"] = ticker
    except Exception as e:
        logger.error(f"{exchange}:{ticker} - download failed, {e}")
    else:
        logger.info(f"{exchange}:{ticker} - download success")
        return rates


def write_bigquery(rates: pd.DataFrame, table_id: str) -> None:
    """将数据框写入bigquery表，用户先创建数据集
    
    Args:
        rates (DataFrame): 融资利率数据
        table_id (str): 表id，'<project_id>.<dataset_name>.<table_name>', 其中'<project_id>'可忽略
    """
    client = bigquery.Client()
    job_config = bigquery.LoadJobConfig(
        schema=[
            bigquery.SchemaField("funding_time", "DATETIME"),
            bigquery.SchemaField("ticker", "STRING"),
            bigquery.SchemaField("token", "STRING"),
            bigquery.SchemaField("exchange", "STRING"),
            bigquery.SchemaField("funding_rate", "FLOAT64")
        ]
    )
    job = client.load_table_from_dataframe(rates, table_id, job_config=job_config)
    job.result()
    

def delete_rows(table_id: str,
                exchanges: List[str],
                tokens: List[str],
                start_date: Any,
                end_date: Any) -> None:
    """先删除数据，然后再写入，避免重复记录，类似于upsert功能"""
    client = bigquery.Client()
    sql = f"""
    DELETE FROM `{table_id}`
    WHERE exchange IN UNNEST(@exchanges)
        AND token IN UNNEST(@tokens)
        AND funding_time >= @start_date
        AND funding_time <= @end_date
    """
    start_date = parse(start_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
    end_date = parse(end_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter("exchanges", "STRING", exchanges),
            bigquery.ArrayQueryParameter("tokens", "STRING", tokens),
            bigquery.ScalarQueryParameter("start_date", "DATETIME", start_date),
            bigquery.ScalarQueryParameter("end_date", "DATETIME", end_date)
        ]
    )
    try:
        job = client.query(sql, job_config=job_config)
        job.result()
    except NotFound:  # 如果表不存在，忽略异常，没必要删除数据
        pass


if __name__ == "__main__":
    # set parameters
    exchanges = ["binance", "ftx"]  # must be list
    tokens = [  # must be list
        "BTC", "ETH", "BNB", "XRP",
        "ADA", "SOL", "DOT", "DOGE",
        "SHIB", "MATIC", "AVAX", "TRX",
        "UNI", "ATOM", "LTC", "OKB",
        "NEAR", "FTT", "LINK", "CRO",
        "ALGO", "FLOW", "VET", "ICP",
        "FIL", "APE", "EOS", "FTM",
        "RAY", "CAKE", "CEL", "RUNE",
        "STX", "WAVES", "KSM", "CRV",
        "OP", "BAL", "SUSHI"
    ]
    start_date = "2022-02-01"  # default time zone UTC
    end_date = "2022-09-15 23:59:00"  # default time zone UTC
    threadpool_workers = 3
    table_id = "cryptomodels.funding_rate"  # <dataset_name>.<table_name>

    # download data via threading
    with ThreadPoolExecutor(threadpool_workers) as executor:
        futures = [executor.submit(fetch_funding_rates, exchange, token, start_date, end_date) \
            for exchange in exchanges for token in tokens]
        rates = [future.result() for future in as_completed(futures)]
    
    # merge data
    rates_joined = pd.concat(rates).reset_index()
    
    # write data to bigquery
    logger.info(f"Write data to bigquery, table id: {table_id}")
    delete_rows(table_id, exchanges, tokens, start_date, end_date)
    write_bigquery(rates_joined, table_id)
    logger.info("Write data to bigquery done!")
