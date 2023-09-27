import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple, Type, Union

import backtrader as bt
import numpy as np
import pandas as pd
from backtrader import Strategy
from backtrader.feeds import GenericCSVData
from ffn.core import PerformanceStats

from .analyzers import ReturnAnalyzer, TradeAnalyzer


def dict_to_str(d: Dict[str, Any]) -> str:
    """Convert a dictionary to a string representation."""
    key_value_list = [k + "=" + str(v) for k, v in d.items()]
    return ",".join(key_value_list)


@dataclass
class BacktestResult:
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


@dataclass
class OptimizationResult:
    """Container class to store the results of an optimization run."""

    optimized_parameter_names: List[str]
    backtest_results: List[BacktestResult] = field(repr=False)

    @property
    def optimized_parameter_combinations(self) -> List[Dict[str, Any]]:
        combinations = []
        for res in self.backtest_results:
            # use dict comprehension to get optimized parameters
            opt_params = {
                k: v
                for k, v in res.parameters.items()
                if k in self.optimized_parameter_names
            }
            combinations.append(opt_params)
        return combinations

    @property
    def stats_table(self) -> pd.DataFrame:
        stats = [
            {**params, **res.key_stats}
            for params, res in zip(
                self.optimized_parameter_combinations, self.backtest_results
            )
        ]
        return pd.DataFrame.from_records(stats)

    @property
    def equity_curves(self) -> pd.DataFrame:
        cols = [dict_to_str(params) for params in self.optimized_parameter_combinations]
        table = pd.concat([res.equity_curve for res in self.backtest_results], axis=1)
        table.columns = cols
        return table


class BacktestOperator:
    """Public interface for backtest and optimize strategy

    Args:
        ticker (str): ticker of the asset
        filepath (str): filepath of the data
        from_date (dt.datetime): start date of the backtest
        to_date (dt.datetime): end date of the backtest
        data_class (Type[GenericCSVData]): data class
        strategy_class (Type[Strategy]): strategy class
        initial_capital (float, optional): initial capital. Defaults to 10000.0.
        commission (float, optional): commission rate. Defaults to 0.001. 0.001 means 0.1%.
        leverage (int, optional): leverage. Defaults to 1.
        annualized_factor (int, optional): annualized factor. Defaults to 365.
        **default_strat_params: default strategy parameters, could be overwritten by backtest and optimize
    """

    def __init__(
        self,
        ticker: str,
        filepath: str,
        from_date: dt.datetime,
        to_date: dt.datetime,
        data_class: Type[GenericCSVData],
        strategy_class: Type[Strategy],
        initial_capital: float = 10000.0,
        commission: float = 0.001,
        leverage: int = 2,
        annualized_factor: int = 365,
        **default_strat_params
    ) -> None:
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

    def backtest(self, **kwargs) -> BacktestResult:
        """Run backtest with given strategy parameters, if not given, use default parameters, otherwise
        overwrite default parameters.
        """
        # update strategy parameters
        strat_params = self.default_strat_params.copy()
        strat_params.update(kwargs)

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # add strategy
        cerebro.addstrategy(self.strategy_class, **strat_params)

        # run strategy
        res = cerebro.run(tradehistory=True)

        return self.get_backtest_result(res[0])

    def optimize(self, **kwargs) -> OptimizationResult:
        """Run optimization with given strategy parameters, optimized parameters must be iterable."""
        # update strategy parameters
        strat_params = self.default_strat_params.copy()
        strat_params.update(kwargs)

        # identify names of optimized parameters
        optimized_params = [
            k
            for k, v in strat_params.items()
            if not isinstance(v, str) and hasattr(v, "__iter__")
        ]

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # optimize strategy
        cerebro.optstrategy(self.strategy_class, **strat_params)

        # run optimization
        results = cerebro.run(tradehistory=True)

        return OptimizationResult(
            optimized_parameter_names=optimized_params,
            backtest_results=[self.get_backtest_result(res[0]) for res in results],
        )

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

    def get_backtest_result(
        self, strat: Union[bt.Strategy, bt.OptReturn]
    ) -> BacktestResult:
        return BacktestResult(
            parameters=deepcopy(strat.params.__dict__),
            return_analyzer=strat.analyzers.getbyname("return_analyzer"),
            trade_analyzer=strat.analyzers.getbyname("trade_analyzer"),
        )
