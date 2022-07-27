import requests
import pandas as pd


def fetch_fear_index(limit: int = 10) -> pd.DataFrame:
    """下载恐慌和贪婪指数历史数据
    
    Args:
        limit (int): 历史数据长度，10表示最新10天的数据，0表示全部历史数据
        
    Returns:
        pd.DataFrame
    """
    url = "https://api.alternative.me/fng/"
    resp = requests.get(url, params={"limit": limit})
    data = resp.json()
    
    return (
        pd.DataFrame.from_records(data["data"], exclude=["time_until_update"])
          .astype({"value": "float64"})
          .assign(date=lambda x: pd.to_datetime(x.timestamp, unit="s", utc=True))
          .sort_values("date", ascending=True)
          .set_index("date")
          .drop(columns=["timestamp"])
          .rename(columns={"value_classification": "classification"})
    )