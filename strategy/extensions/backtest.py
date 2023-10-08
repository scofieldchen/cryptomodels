from copy import deepcopy
from typing import Union

import backtrader as bt

from .analyzers import ReturnAnalyzer, TradeAnalyzer
from .data_types import BacktestConfig, BacktestResult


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


def backtest_strategy(backtest_config: BacktestConfig, **kwargs) -> BacktestResult:
    """Runs a backtest with the give strategy parameters

    Args:
        backtest_config (BacktestConfig): Configuration parameters for the backtest
        **kwargs: Parameters for the strategy class
    """
    cerebro = get_cerebro(backtest_config)
    cerebro.addstrategy(backtest_config.strategy_class, **kwargs)
    results = cerebro.run(tradehistory=True)
    return get_backtest_result(results[0])
