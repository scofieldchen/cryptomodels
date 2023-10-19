import datetime as dt
from copy import deepcopy
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple, Type, Union

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objs as go
from ffn.core import PerformanceStats
from backtrader.feeds import GenericCSVData
from backtrader import Strategy

from .analyzers import ReturnAnalyzer, TradeAnalyzer
from .utils import plot_train_test_equity_curve


class StabilityType(Enum):
    ABSOLUTE_DEVIATION = "absolute_deviation"
    PERCENTAGE_DEVIATION = "percentage_deviation"
    STANDARD_DEVIATION = "standard_deviation"


@dataclass
class BacktestConfig:
    """Store configuration parameters for backtesting."""

    ticker: str
    filepath: str
    from_date: dt.datetime
    to_date: dt.datetime
    data_class: Type[GenericCSVData]
    strategy_class: Type[Strategy]
    initial_capital: float = 10000.0
    commission: float = 0.0
    leverage: int = 1
    annualized_factor: int = 365


@dataclass
class TrainTestBacktestConfig:
    """Store configuration parameters for train-test backtesting."""

    ticker: str
    filepath: str
    train_from_date: dt.datetime
    train_to_date: dt.datetime
    test_from_date: dt.datetime
    test_to_date: dt.datetime
    data_class: Type[GenericCSVData]
    strategy_class: Type[Strategy]
    initial_capital: float = 10000.0
    commission: float = 0.0
    leverage: int = 1
    annualized_factor: int = 365

    @property
    def train_config(self) -> BacktestConfig:
        return BacktestConfig(
            ticker=self.ticker,
            filepath=self.filepath,
            from_date=self.train_from_date,
            to_date=self.train_to_date,
            data_class=self.data_class,
            strategy_class=self.strategy_class,
            initial_capital=self.initial_capital,
            commission=self.commission,
            leverage=self.leverage,
            annualized_factor=self.annualized_factor,
        )

    @property
    def test_config(self) -> BacktestConfig:
        return BacktestConfig(
            ticker=self.ticker,
            filepath=self.filepath,
            from_date=self.test_from_date,
            to_date=self.test_to_date,
            data_class=self.data_class,
            strategy_class=self.strategy_class,
            initial_capital=self.initial_capital,
            commission=self.commission,
            leverage=self.leverage,
            annualized_factor=self.annualized_factor,
        )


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
    def final_capital(self) -> float:
        return self.equity_curve.iloc[-1]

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

    def plot_maximum_adverse_excursion(self, width: int = 1000, height: int = 618):
        trades = self.trades.copy()
        # calculate absolute maximum drawdown in percentage
        mdd = np.where(
            trades["side"] == "long",
            trades["max_adverse_price"] / trades["entry_price"] - 1,
            trades["entry_price"] / trades["max_adverse_price"] - 1,
        )
        abs_mdd = np.abs(mdd)

        # calculate absolute realized pnl in percentage
        abs_pnl = trades["net_pnl"].abs() / trades["value"].abs()

        # binary variable to indicate whether the trade is profitable
        is_profitable = np.where(trades["net_pnl"] > 0, "win", "lose")
        color_map = {"win": "green", "lose": "red"}
        symbol_map = {"win": "triangle-up", "lose": "triangle-down"}

        # MAE plot
        # if the trade is profitable, the shape is upward triangle and the color is green
        # if the trade is unprofitable, the shape is downward triangle and the color is red
        fig = px.scatter(
            x=abs_mdd,
            y=abs_pnl,
            color=is_profitable,
            color_discrete_map=color_map,
            symbol=is_profitable,
            symbol_map=symbol_map,
            opacity=0.7,
        )
        fig.update_traces(marker=dict(size=8))
        fig.update_xaxes(title_text="Drawdown", tickformat=".0%")
        fig.update_yaxes(title_text="Realized Profit(Loss)", tickformat=".0%")
        fig.update_layout(
            title="Maximum Adverse Excursion",
            width=width,
            height=height,
            showlegend=False,
        )
        fig.show()

    def plot_maximum_favorable_excursion(self, width: int = 1000, height: int = 618):
        trades = self.trades.copy()
        # calculate run-up in percentage
        runup = np.where(
            trades["side"] == "long",
            trades["max_favorable_price"] / trades["entry_price"] - 1,
            trades["entry_price"] / trades["max_favorable_price"] - 1,
        )

        # calculate absolute realized pnl in percentage
        abs_pnl = trades["net_pnl"].abs() / trades["value"].abs()

        # binary variable to indicate whether the trade is profitable
        is_profitable = np.where(trades["net_pnl"] > 0, "win", "lose")
        color_map = {"win": "green", "lose": "red"}
        symbol_map = {"win": "triangle-up", "lose": "triangle-down"}

        # MFE plot
        # if the trade is profitable, the shape is upward triangle and the color is green
        # if the trade is unprofitable, the shape is downward triangle and the color is red
        fig = px.scatter(
            x=runup,
            y=abs_pnl,
            color=is_profitable,
            color_discrete_map=color_map,
            symbol=is_profitable,
            symbol_map=symbol_map,
            opacity=0.7,
        )
        fig.update_traces(marker=dict(size=8))
        fig.update_xaxes(title_text="Run-up", tickformat=".0%")
        fig.update_yaxes(title_text="Realized Profit(Loss)", tickformat=".0%")
        fig.update_layout(
            title="Maximum Favorable Excursion",
            width=width,
            height=height,
            showlegend=False,
        )
        fig.show()


@dataclass
class TrainTestBacktestResult:
    """Store and analyze the results of a train-test backtest."""

    train_backtest_result: BacktestResult = field(repr=False)
    test_backtest_result: BacktestResult = field(repr=False)

    @property
    def train_test_stats_table(self) -> pd.DataFrame:
        return pd.concat(
            {
                "train": self.train_backtest_result.key_stats,
                "test": self.test_backtest_result.key_stats,
            },
            axis=1,
        )

    def plot_equity_curve(self, width: int = 1000, height: int = 618):
        plot_train_test_equity_curve(
            self.train_backtest_result.equity_curve,
            self.test_backtest_result.equity_curve,
            width,
            height,
        )


@dataclass
class OptimizedParameter:
    """Store information on a parameter to be optimized."""

    name: str
    default: Union[int, float]
    start: Union[int, float]
    end: Union[int, float]
    step: Union[int, float]
    dtype: Type = float
    other_params: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def scan_range(self) -> List[Union[int, float]]:
        if self.dtype == int:
            return list(range(self.start, self.end + self.step, self.step))
        return np.arange(self.start, self.end + self.step, self.step).tolist()

    @property
    def strategy_params(self) -> Dict[str, Any]:
        params = deepcopy(self.other_params)
        params[self.name] = self.scan_range
        return params

    def validate_parameters(self) -> None:
        assert self.start <= self.end, "start must be less than or equal to end"
        assert self.step > 0, "step must be greater than 0"
        assert self.dtype in [int, float], "dtype must be int or float"


@dataclass
class ParameterOptimizationResult:
    """Store information on the results of a single parameter optimization."""

    optimized_parameter: OptimizedParameter
    backtest_results: List[BacktestResult] = field(repr=False)
    target_function: str = field(repr=False)
    stable_regions: List[Tuple[int, int]] = field(repr=False)
    optimal_param_value: Union[int, float] = field(repr=False)
    optimal_performance_metric: float = field(repr=False)

    @property
    def stats_table(self) -> pd.DataFrame:
        stats = [
            {**{self.optimized_parameter.name: param_value}, **bt_res.key_stats}
            for param_value, bt_res in zip(
                self.optimized_parameter.scan_range, self.backtest_results
            )
        ]
        return pd.DataFrame.from_records(stats)

    @property
    def equity_curves(self) -> pd.DataFrame:
        cols = [
            f"{self.optimized_parameter.name}={value}"
            for value in self.optimized_parameter.scan_range
        ]
        table = pd.concat([res.equity_curve for res in self.backtest_results], axis=1)
        table.columns = cols
        return table

    def plot_optimal_parameter(self, width: int = 800, height: int = 500):
        # get performance data
        y = self.stats_table[self.target_function].values

        # plot performance data against parameter
        fig = px.line(
            x=self.optimized_parameter.scan_range,
            y=y,
            width=width,
            height=height,
            markers=True,
            title=f"{self.target_function} vs {self.optimized_parameter.name}",
        )

        # plot stable regions
        for start_idx, end_idx in self.stable_regions:
            x0 = self.optimized_parameter.scan_range[start_idx]
            x1 = self.optimized_parameter.scan_range[end_idx]
            fig.add_vrect(x0=x0, x1=x1, line_width=0, fillcolor="lime", opacity=0.4)

        # plot final optimal parameter
        fig.add_vline(
            x=self.optimal_param_value, line_width=2, line_dash="dot", line_color="red"
        )
        fig.add_hline(
            y=self.optimal_performance_metric,
            line_width=2,
            line_dash="dot",
            line_color="red",
        )

        # update x-axis label and y-axis label
        fig.update_xaxes(title_text=self.optimized_parameter.name)
        fig.update_yaxes(title_text=self.target_function)

        fig.show()


@dataclass
class TrainTestParameterOptimizationResult:
    """Store information on the results of a train-test parameter optimization."""

    train_backtest_result: BacktestResult
    train_optimization_result: ParameterOptimizationResult
    test_backtest_result: BacktestResult

    @property
    def train_stats_table(self) -> pd.DataFrame:
        return self.train_optimization_result.stats_table

    @property
    def train_test_stats_table(self) -> pd.DataFrame:
        return pd.concat(
            {
                "train": self.train_backtest_result.key_stats,
                "test": self.test_backtest_result.key_stats,
            },
            axis=1,
        )

    def plot_equity_curve(self, width: int = 1000, height: int = 618):
        plot_train_test_equity_curve(
            train_equity_curve=self.train_backtest_result.equity_curve,
            test_equity_curve=self.test_backtest_result.equity_curve,
            width=width,
            height=height,
        )

    def plot_optimal_parameter(self, width: int = 800, height: int = 500):
        self.train_optimization_result.plot_optimal_parameter(width, height)
