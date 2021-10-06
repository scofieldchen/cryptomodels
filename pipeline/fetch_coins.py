import math
from typing import Any, Dict, List

import pandas as pd
import requests
from dagster import PresetDefinition, pipeline, solid


def fetch_coins_by_page(quote_currency: str = "usd",
                        per_page: int = 100,
                        page: int = 1) -> List[Dict[str, Any]]:
    params = {
        "vs_currency": quote_currency,
        "order": "market_cap_desc",
        "per_page": per_page,
        "page": page,
        "price_change_percentage": "24h,7d,30d,1y"
    }
    resp = requests.get("https://api.coingecko.com/api/v3/coins/markets", params=params)
    resp.raise_for_status()
    return resp.json()


def clean_data(coins: List[Dict[str, Any]]) -> pd.DataFrame:
    exclude = [
        "image", "high_24h", "low_24h", "price_change_24h",
        "price_change_percentage_24h", "market_cap_change_24h",
        "market_cap_change_percentage_24h", "ath",
        "ath_change_percentage", "ath_date", "atl",
        "atl_change_percentage", "atl_date", "roi",
        "fully_diluted_valuation"
    ]
    df = pd.DataFrame.from_records(coins, exclude=exclude)
    return df


@solid(config_schema={"quote_currency": str, "top": int})
def fetch_coins(context) -> pd.DataFrame:
    quote_currency = context.solid_config["quote_currency"]
    top = context.solid_config["top"]

    pages = math.ceil(top / 100)
    coins = []
    for page in range(1, pages + 1):
        coins_by_page = fetch_coins_by_page(quote_currency, 100, page)
        coins.extend(coins_by_page)
    processed = clean_data(coins)

    return processed.iloc[:top]


@solid(config_schema={"output_path": str})
def write_csv(context, coins: pd.DataFrame) -> None:
    output_path = context.solid_config["output_path"]
    coins.to_csv(output_path, index=False)


@pipeline(
    preset_defs=[
        PresetDefinition(
            name="default",
            run_config={
                "solids": {
                    "fetch_coins": {
                        "config": {
                            "quote_currency": "usd",
                            "top": 200
                        }
                    },
                    "write_csv": {
                        "config": {
                            "output_path": "gs://findata-storage/cryptomodels/top_coins.csv"
                        }
                    }
                }
            }
        )
    ]
)
def fetch_coins_pipeline():
    write_csv(fetch_coins())
