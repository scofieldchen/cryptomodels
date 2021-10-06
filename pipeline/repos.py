from dagster import repository

from fetch_klines import fetch_klines_pipeline


@repository
def crypto_repository():
    return [fetch_klines_pipeline]