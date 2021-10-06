from dagster import build_solid_context, execute_pipeline

from fetch_coins import fetch_coins, fetch_coins_pipeline


def test_fetch_coins():
    context = build_solid_context(config={
        "quote_currency": "usd",
        "top": 100
    })
    coins = fetch_coins(context)
    assert not coins.empty
    assert len(coins) == 100


def test_pipeline():
    result = execute_pipeline(
        fetch_coins_pipeline,
        run_config={
            "solids": {
                "fetch_coins": {
                    "config": {
                        "quote_currency": "usd",
                        "top": 100
                    }
                },
                "write_csv": {
                    "config": {
                        "output_path": "~/cryptomodels/data/coins.csv"
                    }
                }
            }
        }
    )
    assert result.success