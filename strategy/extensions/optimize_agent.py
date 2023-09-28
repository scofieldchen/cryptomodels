import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Sequence, Tuple, Type, Union

import backtrader as bt
import numpy as np
import pandas as pd
from backtrader import Strategy
from backtrader.feeds import GenericCSVData
from ffn.core import PerformanceStats

from .analyzers import ReturnAnalyzer, TradeAnalyzer
from .backtest_agent import BacktestSummary, get_backtest_summary


class StabilityType(Enum):
    ABSOLUTE_DEVIATION = 'absolute_deviation'
    PERCENTAGE_DEVIATION = 'percentage_deviation'
    STANDARD_DEVIATION = 'standard_deviation'


@dataclass
class OptimizeParameter:
    """Store information about an optimized parameter."""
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
    
    def validate_parameters(self) -> None:
        assert self.start <= self.end, "start must be less than or equal to end"
        assert self.step > 0, "step must be greater than 0"
        assert self.dtype in [int, float], "dtype must be int or float"


@dataclass
class OptimizeSummary:
    """Store and analyze the results of an optimization run."""
    optimized_param_name: str
    optimized_param_range: List[Union[int, float]]
    backtest_results: List[BacktestSummary] = field(repr=False)
    
    stable_regions: List[Tuple[int, int]] = field(default_factory=list, init=False, repr=False)
    optimal_param_value: Union[int, float] = field(default=None, init=False, repr=False)
    optimal_target_metric: float = field(default=0, init=False, repr=False)

    def search_optimal_parameter(self,
                                 target_metric_name: str = "pessimistic_return_ratio",
                                 stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
                                 stability_threshold: float = 0.1,
                                 use_default: bool = False,
                                 default_value: Union[int, float] = None,
                                 verbose: bool = False
                                 ) -> None:
        # get targets
        target_metrics = [res.key_stats[target_metric_name] for res in self.backtest_results]
        for param, metric in zip(self.optimized_param_range, target_metrics):
            self.log(f"{self.optimized_param_name}={param}: {metric:.3f}", verbose)

        # find stable parameter plateaus
        self.stable_regions = find_stable_plateaus(target_metrics, stability_type, stability_threshold)

        # If there is no stable parameter region, look for peak performance or use default values
        # if there is a stable parameter region, determine optimal parameter
        if self.stable_regions:
            self.log(f"Stable regions found: {self.stable_regions}", verbose)
            # Iterate over all stable regions, find the one that maximizes the objective function
            # and pick the optimal parameters from that interval
            for region in self.stable_regions:
                optimal_param, target_metric = determine_optimal_param(
                    self.optimized_param_range, target_metrics, region
                )
                if target_metric > self.optimal_target_metric:
                    self.optimal_param_value = optimal_param
                    self.optimal_target_metric = target_metric
        else:
            self.log(f"No stable regions found", verbose)
            if use_default:
                self.log("Using default value", verbose)
                self.optimal_param_value = default_value
            else:
                self.log("Using peak performance", verbose)
                idx = np.argmax(target_metrics)
                self.optimal_param_value = self.optimized_param_range[idx]
                self.optimal_target_metric = target_metrics[idx]

        self.log(f"Optimal parameter: {self.optimal_param_value}", verbose)
        self.log(f"Optimal target metric: {self.optimal_target_metric:.3f}", verbose)

    def log(self, text: str, verbose: bool = False) -> None:
        if verbose:
            print(text)

    def plot_optimal_parameter(self):
        pass


class OptimizeAgent:
    """Public interface to optimize a strategy"""
    def __init__(
        self,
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

    def run(self, params: List[OptimizeParameter]) -> OptimizeSummary:
        """Run optimization with given parameters"""
        pass

    def optimize(self, opt_param: OptimizeParameter) -> OptimizeSummary:
        """Optimize a single parameter"""
        # update strategy parameters
        opt_param.validate_parameters()
        strat_params = deepcopy(self.default_strat_params)
        strat_params.update({opt_param.name: opt_param.scan_range})

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # add strategy
        cerebro.optstrategy(self.strategy_class, **strat_params)

        # run optimization
        results = cerebro.run(tradehistory=True)

        bt_results = [get_backtest_summary(res[0]) for res in results]
        return OptimizeSummary(opt_param.name, opt_param.scan_range, bt_results)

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

        # add analyzers
        cerebro.addanalyzer(
            ReturnAnalyzer,
            _name="return_analyzer",
            annualized_factor=self.annualized_factor,
            initial_capital=self.initial_capital,
        )
        cerebro.addanalyzer(TradeAnalyzer, _name="trade_analyzer")

        return cerebro


def find_stable_plateaus(performance_data: Sequence[float],
                         stability_type: StabilityType = StabilityType.ABSOLUTE_DEVIATION,
                         stability_threshold: float = 0.1) -> List[Tuple[int, int]]:
    """Find stable performance plateaus in the given performance data.
    
    Args:
        performance_data (Sequence[float]): A list of historical performance metrics (e.g., Sharpe ratio,
            return, or drawdown) for different parameter values.
        stability_type (StabilityType, optional): The type of stability threshold.
        stability_threshold (float, optional): The maximum difference between consecutive
            performance metrics to consider a region as stable.

    Returns:
        List[Tuple[int, int]]: A list of tuples representing the start and end indices of the stable regions
            in the performance data.
    """
    stable_regions = []
    start_index = 0
    std_dev = np.std(performance_data)

    for i in range(1, len(performance_data) - 1):
        prev_diff = np.abs(performance_data[i] - performance_data[i - 1])
        next_diff = np.abs(performance_data[i + 1] - performance_data[i])

        if stability_type is StabilityType.ABSOLUTE_DEVIATION:
            if prev_diff <= stability_threshold and next_diff <= stability_threshold:
                continue
        elif stability_type is StabilityType.PERCENTAGE_DEVIATION:
            prev_diff = np.abs((performance_data[i] - performance_data[i - 1]) / performance_data[i - 1])
            next_diff = np.abs((performance_data[i + 1] - performance_data[i]) / performance_data[i])
            if prev_diff <= stability_threshold and next_diff <= stability_threshold:
                continue
        elif stability_type is StabilityType.STANDARD_DEVIATION:
            if prev_diff <= stability_threshold * std_dev and next_diff <= stability_threshold * std_dev:
                continue
        
        if i - start_index > 1:
            stable_regions.append((start_index, i))
        start_index = i + 1

    if len(performance_data) - start_index > 1:
        stable_regions.append((start_index, len(performance_data) - 1))

    return stable_regions
    

def determine_optimal_param(parameter_data: Sequence[Union[int, float]],
                            performance_data: Sequence[float],
                            stable_region: Tuple[int, int]) -> Tuple[Union[int,float], float]:
    """Determine optimal parameter value within a stable region.
    
    Args:
        parameter_data (Sequence[Union[int, float]]): A sequence of parameter values.
        performace_data (Sequence[float]): A sequence of historical performance metrics.
        stable_region (Tuple[int, int]): A tuple representing the start and end indices of a stable region.

    Returns:
        Tuple[Union[int,float], float]: A tuple representing the optimal parameter value and the maximum
            performance metric within the stable region.
    """
    start_idx, end_idx = stable_region
    performance_data_region = performance_data[start_idx:end_idx]
    optimal_param_idx = np.argmax(performance_data_region) + start_idx
    optimal_param = parameter_data[optimal_param_idx]
    max_performance_metric = np.max(performance_data_region)
    return optimal_param, max_performance_metric