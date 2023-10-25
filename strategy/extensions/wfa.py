import datetime as dt
from copy import deepcopy
from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd
import plotly.express as px
from backtrader import Strategy
from backtrader.feeds import GenericCSVData
from sklearn.model_selection import TimeSeriesSplit
from tabulate import tabulate

from extensions.backtest import robust_backtest_strategy
from extensions.data_types import (
    OptimizedParameter,
    StabilityType,
    TrainTestBacktestConfig,
    TrainTestBacktestResult,
)
from extensions.optimize import optimize_parameter
from extensions.utils import log


@dataclass
class WFAConfig:
    ticker: str
    filepath: str
    data_class: GenericCSVData
    strategy_class: Strategy
    train_size: dt.timedelta
    test_size: dt.timedelta
    splits: int = 3
    kline_interval: dt.timedelta = dt.timedelta(days=1)
    min_train_size_percent: float = 0.8
    date_column: str = "datetime"
    initial_capital: float = 10000.0
    commission: float = 0.0
    leverage: int = 1
    annualized_factor: int = 365

    def get_train_test_splits(self) -> List[TrainTestBacktestConfig]:
        # Read data, parse dates and set index
        df = pd.read_csv(self.filepath, parse_dates=True, index_col=self.date_column)

        # Adjust train/test size to kline interval
        train_size_klines = int(self.train_size / self.kline_interval)
        test_size_klines = int(self.test_size / self.kline_interval)

        # Split data into train/test
        split_configs: list[TrainTestBacktestConfig] = []
        tss = TimeSeriesSplit(
            n_splits=self.splits,
            max_train_size=train_size_klines,
            test_size=test_size_klines,
        )

        for _, (train_index, test_index) in enumerate(tss.split(df)):
            if len(train_index) >= train_size_klines * self.min_train_size_percent:
                train_from_date, *_, train_to_date = df.index[train_index]
                test_from_date, *_, test_to_date = df.index[test_index]
                split_configs.append(
                    TrainTestBacktestConfig(
                        ticker=self.ticker,
                        filepath=self.filepath,
                        train_from_date=train_from_date,
                        train_to_date=train_to_date,
                        test_from_date=test_from_date,
                        test_to_date=test_to_date,
                        data_class=self.data_class,
                        strategy_class=self.strategy_class,
                        initial_capital=self.initial_capital,
                        commission=self.commission,
                        leverage=self.leverage,
                        annualized_factor=self.annualized_factor,
                    )
                )

        return split_configs

    def check_splits(self) -> None:
        """Check train/test splits details"""
        split_configs = self.get_train_test_splits()
        for i, split_config in enumerate(split_configs):
            print(f"Split {i+1}")
            print(
                f"  Train: {split_config.train_from_date} - {split_config.train_to_date}, {(split_config.train_to_date - split_config.train_from_date).days} days"
            )
            print(
                f"  Test: {split_config.test_from_date} - {split_config.test_to_date}, {(split_config.test_to_date - split_config.test_from_date).days} days"
            )


TABLE_FORMATTER = {
    "start_date": lambda x: x,
    "end_date": lambda x: x,
    "total_return": lambda x: f"{x:.2%}",
    "sharpe": lambda x: f"{x:.2f}",
    "cagr": lambda x: f"{x:.2%}",
    "max_drawdown": lambda x: f"{x:.2%}",
    "total_trades": lambda x: f"{x:.1f}",
    "win_rate": lambda x: f"{x:.2%}",
    "profit_factor": lambda x: f"{x:.2f}",
    "pessimistic_return_ratio": lambda x: f"{x:.2%}",
}


@dataclass
class WFAResult:
    """Walk forward analysis result."""

    split_configs: List[TrainTestBacktestConfig]
    split_results: List[TrainTestBacktestResult]
    optimized_param_names: List[str]

    @property
    def train_dates(self) -> pd.DataFrame:
        """Get all train dates for each split"""
        start_dates = [c.train_from_date for c in self.split_configs]
        end_dates = [c.train_to_date for c in self.split_configs]
        dates_df = pd.DataFrame({"start_date": start_dates, "end_date": end_dates})
        return dates_df

    @property
    def test_dates(self) -> pd.DataFrame:
        """Get all test dates for each split"""
        start_dates = [c.test_from_date for c in self.split_configs]
        end_dates = [c.test_to_date for c in self.split_configs]
        dates_df = pd.DataFrame({"start_date": start_dates, "end_date": end_dates})
        return dates_df

    @property
    def optimal_parameters(self) -> pd.DataFrame:
        """Get all optimal parameters for each split"""
        optimal_param_values = {}
        for name in self.optimized_param_names:
            optimal_param_values[name] = [
                r.train_backtest_result.parameters[name] for r in self.split_results
            ]
        optimal_param_values_df = pd.DataFrame(optimal_param_values)
        return pd.concat([self.train_dates, optimal_param_values_df], axis=1)

    @property
    def train_performance(self) -> pd.DataFrame:
        """Get performance metrics for all training sets"""
        stats = [r.train_backtest_result.key_stats for r in self.split_results]
        stats_df = (
            pd.concat(stats, axis=1)
            .transpose()
            .drop(
                columns=["sortino", "calmar", "avg_drawdown", "avg_winning_to_losing"]
            )
        )
        joined_df = pd.concat([self.train_dates, stats_df], axis=1)
        return joined_df

    @property
    def test_performance(self) -> pd.DataFrame:
        """Get performance metrics for all testing sets"""
        stats = [r.test_backtest_result.key_stats for r in self.split_results]
        stats_df = (
            pd.concat(stats, axis=1)
            .transpose()
            .drop(
                columns=["sortino", "calmar", "avg_drawdown", "avg_winning_to_losing"]
            )
        )
        joined_df = pd.concat([self.test_dates, stats_df, self.wfe], axis=1)
        return joined_df

    @property
    def wfe(self) -> pd.Series:
        """Get walk forward efficiency for each split"""
        out = []
        for config, result in zip(self.split_configs, self.split_results):
            # calculate annualized pnl for training set
            train_pnl = result.train_backtest_result.trades["net_pnl"].sum()
            train_days = (config.train_to_date - config.train_from_date).days
            train_annualized_pnl = train_pnl / train_days * 365
            # calculate annualized pnl for testing set
            test_pnl = result.test_backtest_result.trades["net_pnl"].sum()
            test_days = (config.test_to_date - config.test_from_date).days
            test_annualized_pnl = test_pnl / test_days * 365
            # calculate wfe
            out.append(test_annualized_pnl / train_annualized_pnl)
        return pd.Series(out, name="wfe")

    @property
    def test_performance_summary(self) -> pd.DataFrame:
        """Get summary of performance metrics for all testing sets"""
        return (
            self.test_performance.drop(columns=["start_date", "end_date"])
            .agg(["mean", "max", "min", "std"])
            .rename(
                index={
                    "mean": "Average",
                    "max": "Maximum",
                    "min": "Minimum",
                    "std": "Standard Deviation",
                }
            )
        )

    @property
    def overal_wfe(self) -> float:
        """Get overall walk forward efficiency"""
        # calculate annualized pnl for training set
        split_train_pnl = [
            r.train_backtest_result.trade_stats["all"]["net_pnl"]
            for r in self.split_results
        ]
        train_total_pnl = np.sum(split_train_pnl)
        train_total_days = (
            self.split_configs[-1].train_to_date - self.split_configs[0].train_from_date
        ).days
        train_annualized_pnl = train_total_pnl / train_total_days * 365

        # calculate annualized pnl for testing set
        split_test_pnl = [
            r.test_backtest_result.trade_stats["all"]["net_pnl"]
            for r in self.split_results
        ]
        test_total_pnl = np.sum(split_test_pnl)
        test_total_days = (
            self.split_configs[-1].test_to_date - self.split_configs[0].test_from_date
        ).days
        test_annualized_pnl = test_total_pnl / test_total_days * 365

        # calculate wfe
        return test_annualized_pnl / train_annualized_pnl

    @property
    def test_cumulative_pnl(self) -> pd.Series:
        """Get cumulative pnl for all testing sets"""
        equity_curves = [
            r.test_backtest_result.equity_curve for r in self.split_results
        ]
        equity_curves_diff = [curve.diff().dropna() for curve in equity_curves]
        equity_curves_joined = pd.concat(equity_curves_diff, axis=0)
        cumulative_pnl = equity_curves_joined.cumsum()
        return cumulative_pnl

    def plot_test_equity_curve(self, width: int = 1000, height: int = 618):
        """Plot equity curve for all testing sets"""
        fig = px.line(
            self.test_cumulative_pnl,
            width=width,
            height=height,
            title="Testing Equity Curve",
        )
        for date in self.test_dates["end_date"][:-1]:
            fig.add_vline(x=date, line_dash="dot", line_color="green", line_width=2)
        fig.show()

    def summary_report(self) -> str:
        """Show summary report"""
        table_optimal_params = tabulate(
            self.optimal_parameters, headers="keys", tablefmt="rounded_grid"
        )

        table_train_performance = self.train_performance.transform(TABLE_FORMATTER)
        table_train_performance = tabulate(
            table_train_performance, headers="keys", tablefmt="rounded_grid"
        )

        table_formatter = deepcopy(TABLE_FORMATTER)
        table_formatter.update({"wfe": lambda x: f"{x:.2%}"})
        table_test_performance = self.test_performance.transform(table_formatter)
        table_test_performance = tabulate(
            table_test_performance, headers="keys", tablefmt="rounded_grid"
        )

        table_formatter.pop("start_date")
        table_formatter.pop("end_date")
        table_test_summary = self.test_performance_summary.transform(table_formatter)
        table_test_summary = tabulate(
            table_test_summary, headers="keys", tablefmt="rounded_grid"
        )

        return f"""Walk Forward Analysis Result
=================================
Ticker: {self.split_configs[0].ticker}
Timeframe: {self.split_configs[0].data_class.__name__}
Strategy: {self.split_configs[0].strategy_class.__name__}
Splits: {len(self.optimal_parameters)}

Optimal Parameters
------------------
{table_optimal_params}

Training Performance
--------------------
{table_train_performance}

Testing Performance
-------------------
{table_test_performance}

Testing Performance Summary
---------------------------
{table_test_summary}

Overall Walk Forward Efficiency: {self.overal_wfe:.2%}
"""


def optimize_strategy(
    config: TrainTestBacktestConfig,
    params: List[OptimizedParameter],
    target_function: str = "pessimistic_return_ratio",
    stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
    stability_threshold: float = 0.1,
    peak_search: bool = False,
    verbose: bool = False,
    **kwargs,
) -> TrainTestBacktestResult:
    """Optimize strategy parameters using train/test backtesting.

    Args:
        config (TrainTestBacktestConfig): Train/test backtesting config.
        params (List[OptimizedParameter]): List of parameters to optimize.
        target_function (str, optional): Target function to optimize. Defaults to "pessimistic_return_ratio".
        stability_type (StabilityType, optional): Stability type. Defaults to StabilityType.PERCENTAGE_DEVIATION.
        stability_threshold (float, optional): Stability threshold. Defaults to 0.1.
        peak_search (bool, optional): Whether to use peak search. Defaults to False.
        verbose (bool, optional): Whether to print logs. Defaults to False.
        kwargs: Other parameters for the strategy class

    Returns:
        TrainTestBacktestResult: Result of the optimization.
    """
    # Keep track of optimal parameters
    optimal_params = {**kwargs}

    # Optimize one parameter at a time, using the optimal result of the previous parameter for each optimization
    for param in params:
        log(f"Optimize {param.name}...", verbose=verbose)
        res = optimize_parameter(
            config=config.train_config,
            param=param,
            target_function=target_function,
            stability_type=stability_type,
            stability_threshold=stability_threshold,
            peak_search=peak_search,
            verbose=verbose,
            **optimal_params,
        )
        optimal_params.update({param.name: res.optimal_param_value})
        log(f"Optimize {param.name} complete.", verbose=verbose)
        log(f"Optimal params: {optimal_params}\n", verbose=verbose)

    # apply optimal settings to train/test
    log("Apply optimal settings to train/test...", verbose=verbose)
    res = robust_backtest_strategy(config, **optimal_params)
    log("Backtest complete.", verbose=verbose)

    return res


def run_wfa(
    config: WFAConfig,
    params: List[OptimizedParameter],
    target_function: str = "pessimistic_return_ratio",
    stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
    stability_threshold: float = 0.1,
    peak_search: bool = False,
    verbose: bool = False,
    **kwargs,
) -> WFAResult:
    """Run walk forward analysis.

    Args:
        config (WFAConfig): Walk forward analysis config.
        params (List[OptimizedParameter]): List of parameters to optimize.
        target_function (str, optional): Target function to optimize. Defaults to "pessimistic_return_ratio".
        stability_type (StabilityType, optional): Stability type. Defaults to StabilityType.PERCENTAGE_DEVIATION.
        stability_threshold (float, optional): Stability threshold. Defaults to 0.1.
        peak_search (bool, optional): Whether to use peak search. Defaults to False.
        verbose (bool, optional): Whether to print logs. Defaults to False.
        kwargs: Other parameters for the strategy class

    Returns:
        WFAResult: Result of the walk forward analysis.
    """
    # Get train/test splits
    split_configs = config.get_train_test_splits()

    # Run multiple optimization/backtests
    wfa_results = []
    for i, train_test_config in enumerate(split_configs):
        log(f"Round: {i+1}", verbose=verbose)
        log("-" * 30, verbose=verbose)
        res = optimize_strategy(
            config=train_test_config,
            params=params,
            target_function=target_function,
            stability_type=stability_type,
            stability_threshold=stability_threshold,
            peak_search=peak_search,
            verbose=verbose,
            **kwargs,
        )
        wfa_results.append(res)
        log(f"Round {i+1} complete.", verbose=verbose)
        log("-" * 30 + "\n", verbose=verbose)

    return WFAResult(
        split_configs=split_configs,
        split_results=wfa_results,
        optimized_param_names=[p.name for p in params],
    )
