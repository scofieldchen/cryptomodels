from copy import deepcopy
from typing import Union

import backtrader as bt

from .analyzers import ReturnAnalyzer, TradeAnalyzer
from .data_types import (
    BacktestConfig,
    BacktestResult,
    TrainTestBacktestConfig,
    TrainTestBacktestResult,
)


def get_cerebro(backtest_config: BacktestConfig) -> bt.Cerebro:
    cerebro = bt.Cerebro()
    cerebro.broker.set_cash(backtest_config.initial_capital)
    cerebro.broker.set_shortcash(False)
    cerebro.broker.setcommission(
        commission=backtest_config.commission, leverage=backtest_config.leverage
    )
    data = backtest_config.data_class(
        dataname=backtest_config.filepath,
        fromdate=backtest_config.from_date,
        todate=backtest_config.to_date,
    )
    cerebro.adddata(data, name=backtest_config.ticker)
    cerebro.addanalyzer(
        ReturnAnalyzer,
        _name="return_analyzer",
        annualized_factor=backtest_config.annualized_factor,
        initial_capital=backtest_config.initial_capital,
    )
    cerebro.addanalyzer(TradeAnalyzer, _name="trade_analyzer")
    return cerebro


def get_backtest_result(strat: Union[bt.Strategy, bt.OptReturn]) -> BacktestResult:
    return BacktestResult(
        parameters=deepcopy(strat.params.__dict__),
        return_analyzer=strat.analyzers.getbyname("return_analyzer"),
        trade_analyzer=strat.analyzers.getbyname("trade_analyzer"),
    )


def backtest_strategy(config: BacktestConfig, **kwargs) -> BacktestResult:
    """Runs a backtest with the give strategy parameters

    Args:
        backtest_config (BacktestConfig): Configuration parameters for the backtest
        **kwargs: Parameters for the strategy class
    """
    cerebro = get_cerebro(config)
    cerebro.addstrategy(config.strategy_class, **kwargs)
    results = cerebro.run(tradehistory=True)
    return get_backtest_result(results[0])


def robust_backtest_strategy(
    config: TrainTestBacktestConfig, **kwargs
) -> TrainTestBacktestResult:
    """Run backtest on training set, then test on test set"""
    train_config = BacktestConfig(
        ticker=config.ticker,
        filepath=config.filepath,
        from_date=config.train_from_date,
        to_date=config.train_to_date,
        data_class=config.data_class,
        strategy_class=config.strategy_class,
        initial_capital=config.initial_capital,
        commission=config.commission,
        leverage=config.leverage,
        annualized_factor=config.annualized_factor,
    )
    train_result = backtest_strategy(train_config, **kwargs)

    test_config = BacktestConfig(
        ticker=config.ticker,
        filepath=config.filepath,
        from_date=config.test_from_date,
        to_date=config.test_to_date,
        data_class=config.data_class,
        strategy_class=config.strategy_class,
        initial_capital=train_result.final_capital,
        commission=config.commission,
        leverage=config.leverage,
        annualized_factor=config.annualized_factor,
    )
    test_result = backtest_strategy(test_config, **kwargs)

    return TrainTestBacktestResult(
        train_backtest_result=train_result,
        test_backtest_result=test_result,
    )
