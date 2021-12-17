import math
from typing import Any, Dict, List, Optional

import click
import pandas as pd
import requests

URL_CRYPTOC = "https://min-api.cryptocompare.com/data/top/mktcapfull"
URL_COINGECKO = "https://api.coingecko.com/api/v3/coins/markets"


def fetch_cryptoc_top_tokens(top: int = 100) -> pd.DataFrame:
    """Top tokens by marketcap(USD) from CryptoCompare

    Args:
        top (int, optional): Number of top tokens. Defaults to 100.

    Returns:
        pd.DataFrame: name of top tokens
    """
    limit = 100  # 每次查询100个
    pages = math.ceil(top / limit)  # 查询次数
    params = {"limit": limit, "tsym": "USD"}

    tokens = []
    for page in range(pages):
        params.update({"page": page})
        resp = requests.get(URL_CRYPTOC, params).json()
        if "Response" in resp and resp["Response"] == "Error":
            raise Exception(f"Message: {resp['Message']}")
        tokens.append(process_cryptoc_tokens(resp))

    return pd.concat(tokens, ignore_index=True).iloc[:top]


def process_cryptoc_tokens(resp: Dict[str, Any]) -> pd.DataFrame:
    coin_infos = [x["CoinInfo"] for x in resp["Data"]]
    return (
        pd.DataFrame.from_records(coin_infos)
          .loc[:, ["Name", "FullName"]]
    )


def fetch_coingecko_top_tokens(top: int = 100) -> pd.DataFrame:
    """Top tokens by marketcap(USD) from CoinGecko

    Args:
        top (int, optional): Number of top tokens. Defaults to 100.

    Returns:
        pd.DataFrame: token name, symbol, marketcap, total volume
    """
    per_page = 250  # 每次下载250个
    pages = math.ceil(top / per_page)  # 请求次数
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": per_page,
        "sparkline": False
    }

    tokens = []
    for page in range(1, pages + 1):
        params.update({"page": page})
        resp = requests.get(URL_COINGECKO, params).json()
        tokens.append(process_coingecko_tokens(resp))

    return pd.concat(tokens, ignore_index=True).iloc[:top]


def process_coingecko_tokens(resp: List[Dict[str, Any]]) -> pd.DataFrame:
    columns = [
        "symbol", "name", "current_price", "market_cap",
        "market_cap_rank", "fully_diluted_valuation", "total_volume",
        "circulating_supply", "total_supply", "max_supply", "last_updated"
    ]
    return pd.DataFrame.from_records(resp)[columns]


@click.command()
@click.option("-s", "--source", type=click.Choice(["coingecko", "cryptoc"]), default="coingecko",
              help="Data source")
@click.option("-t", "--top", type=click.IntRange(min=1, max=10000), default=200,
              help="Number of top tokens to download")
@click.option("-o", "--output-file", required=False, help="Filepath of output csv")
def main(source, top, output_file):
    """Download top tokens by marketcap from online source, export to csv file"""
    if output_file is None:
        output_file = f"./top_{top}_tokens_{source}.csv"

    if source == "coingecko":
        tokens = fetch_coingecko_top_tokens(top)
    elif source == "cryptoc":
        tokens = fetch_cryptoc_top_tokens(top)
    else:
        raise ValueError("source must be one of ('coingecko', 'cryptoc')")
    
    tokens.to_csv(output_file, index=False)


if __name__ == "__main__":
    main()