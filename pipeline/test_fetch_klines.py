from dagster import build_solid_context, execute_pipeline

from fetch_klines import (fetch_binance_pairs, fetch_klines,
                          fetch_klines_pipeline, process_pairs, read_top_pairs,
                          write_csv)


def test_read_coins():
    context = build_solid_context(config={
        "input_path": "gs://findata-storage-test/cryptomodels/top_coins.csv"
    })
    coins = read_top_pairs(context)
    assert isinstance(coins, list)
    assert len(coins) > 0


def test_fetch_binance_pairs():
    pairs = fetch_binance_pairs()
    assert isinstance(pairs, list)
    assert len(pairs) > 0


def test_process_pairs():
    top_pairs = ["BTC/USDT", "ETH/USDT", "ABC/USDT", "KKK/USDT"]
    binance_pairs = ["BTC/USDT", "ETH/USDT", "ADA/USDT"]
    common_pairs = process_pairs(top_pairs, binance_pairs)
    assert common_pairs == ["BTC/USDT", "ETH/USDT"]


def test_fetch_klines():
    context = build_solid_context(config={
        "start_date": "2021-01-01",
        "end_date": "2021-02-01",
        "freq": "day"
    })
    symbols = ["BTC/USDT", "ETH/USDT"]
    klines = fetch_klines(context, symbols)
    assert not klines.empty


def test_fetch_klines_pipeline():
    result = execute_pipeline(
        fetch_klines_pipeline,
        run_config = {
            "solids": {
                "read_top_pairs": {
                    "config": {
                        "input_path": "gs://findata-storage-test/cryptomodels/top_coins.csv"
                    }
                },
                "fetch_klines": {
                    "config": {
                        "start_date": "2021-01-01",
                        "end_date": "2021-12-31",
                        "freq": "day"
                    },
                },
                "write_csv": {
                    "config": {
                        "output_path": "gs://findata-storage-test/cryptomodels/klines.csv"
                    }
                }
            }
        }
    )
    assert result.success
