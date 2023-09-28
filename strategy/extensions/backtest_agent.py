import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Dict, Type, Union

import backtrader as bt
import pandas as pd
from backtrader import Strategy
from backtrader.feeds import GenericCSVData
from ffn.core import PerformanceStats

from .analyzers import ReturnAnalyzer, TradeAnalyzer


@dataclass
class BacktestSummary:
    """Store and analyze the results of a backtest run."""
    parameters: Dict[str, Any]
    return_analyzer: ReturnAnalyzer = field(repr=False)
    trade_analyzer: TradeAnalyzer = field(repr=False)

    @property
    def equity_curve(self) -> pd.Series:
        return self.return_analyzer.get_analysis()["equity_curve"]

    @property
    def performance_stats(self) -> PerformanceStats:
        return self.return_analyzer.get_analysis()["performance_stats"]

    @property
    def return_stats(self) -> pd.Series:
        stats = self.return_analyzer.get_analysis()
        stats.pop("equity_curve")
        stats.pop("performance_stats")
        return pd.Series(stats)

    @property
    def trades(self) -> pd.DataFrame:
        return self.trade_analyzer.get_analysis()["trades"]

    @property
    def trade_stats(self) -> pd.DataFrame:
        stats = self.trade_analyzer.get_analysis()
        return pd.concat(
            {
                "all": pd.Series(stats["stats"]),
                "long": pd.Series(stats["long_stats"]),
                "short": pd.Series(stats["short_stats"]),
            },
            axis=1,
        )

    @property
    def key_stats(self) -> pd.Series:
        return_stats = self.return_stats
        trade_stats = self.trade_stats["all"]
        return pd.Series(
            dict(
                total_return=return_stats["total_return"],
                sharpe=return_stats["sharpe"],
                sortino=return_stats["sortino"],
                calmar=return_stats["calmar"],
                cagr=return_stats["cagr"],
                max_drawdown=return_stats["max_drawdown"],
                avg_drawdown=return_stats["avg_drawdown"],
                total_trades=trade_stats["total_trades"],
                win_rate=trade_stats["winning_ratio"],
                avg_winning_to_losing=trade_stats["ratio_avg_win_loss"],
                profit_factor=trade_stats["profit_factor"],
                pessimistic_return_ratio=trade_stats["pessimistic_return_ratio"],
            )
        )


class BacktestAgent:
    """Public interface to backtest a strategy"""
    def __init__(self,
                 ticker: str,
                 filepath: str,
                 from_date: dt.datetime,
                 to_date: dt.datetime,
                 data_class: Type[GenericCSVData],
                 strategy_class: Type[Strategy],
                 initial_capital: float = 10000.0,
                 commission: float = 0.0,
                 leverage: int = 1,
                 annualized_factor: int = 365,
                 **default_strat_params) -> None:
        self.ticker = ticker
        self.filepath = filepath
        self.from_date = from_date
        self.to_date = to_date
        self.data_class = data_class
        self.strategy_class = strategy_class
        self.initial_capital = initial_capital
        self.commission = commission
        self.leverage = leverage
        self.annualized_factor = annualized_factor
        self.default_strat_params = default_strat_params
    
    def run(self, **kwargs) -> BacktestSummary:
        """Run backtest with given strategy parameters, if not given, use default parameters"""
        # update strategy parameters
        strat_params = self.default_strat_params.copy()
        strat_params.update(kwargs)

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # add strategy
        cerebro.addstrategy(self.strategy_class, **strat_params)

        # run strategy
        res = cerebro.run(tradehistory=True)

        return get_backtest_summary(res[0])
    
    def initialize_cerebro(self) -> bt.Cerebro:
        # backtest engine
        cerebro = bt.Cerebro()

        # account settings
        cerebro.broker.set_cash(self.initial_capital)
        cerebro.broker.set_shortcash(False)
        cerebro.broker.setcommission(commission=self.commission, leverage=self.leverage)

        # add datafeed
        data = self.data_class(
            dataname=self.filepath, fromdate=self.from_date, todate=self.to_date
        )
        cerebro.adddata(data, name=self.ticker)

        # add analyzer
        cerebro.addanalyzer(
            ReturnAnalyzer,
            _name="return_analyzer",
            annualized_factor=self.annualized_factor,
            initial_capital=self.initial_capital,
        )
        cerebro.addanalyzer(TradeAnalyzer, _name="trade_analyzer")

        return cerebro
    

def get_backtest_summary(strat: Union[bt.Strategy, bt.OptReturn]) -> BacktestSummary:
    return BacktestSummary(
        parameters=deepcopy(strat.params.__dict__),
        return_analyzer=strat.analyzers.getbyname("return_analyzer"),
        trade_analyzer=strat.analyzers.getbyname("trade_analyzer"),
    )