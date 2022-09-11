import requests
import pandas as pd


QUANDL_ID = {
    ("legacy", True): "133741_F_L_ALL",
    ("legacy", False): "133741_FO_L_ALL",
    ("trader", True): "133741_F_ALL",
    ("trader", False): "133741_FO_ALL"
}


def fetch_btc_cot(api_key: str,
                  report_type: str = "legacy",
                  futures_only: bool = True) -> pd.DataFrame:
    """从Quandl获取比特币期货持仓报告
    
    Args:
        api_key (str): API token
        report_type (str): 报告类型，可选值'legacy','trader'，'legacy'表示传统报告，
            'trader'表示金融期货交易者报告
        futures_only (bool): True表示仅包含期货，False表示包含期货和期权
        
    Returns:
        pd.DataFrame, 持仓明细，多头合约，空头合约和未平仓合约
    """
    try:
        _id = QUANDL_ID[(report_type, futures_only)]
    except KeyError:
        raise Exception(f"Invalid report_type or futures_only")
        
    url = f"https://data.nasdaq.com/api/v3/datasets/CFTC/{_id}.json"
    resp = requests.get(url, params={"api_key": api_key})
    dataset = resp.json()["dataset"]
    
    return (
        pd.DataFrame.from_records(dataset["data"], columns=dataset["column_names"])
          .assign(Date=lambda x: pd.to_datetime(x["Date"]))
          .sort_values("Date", ascending=True)
          .set_index("Date")
    )