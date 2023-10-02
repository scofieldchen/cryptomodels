from copy import deepcopy
from typing import List, Sequence, Tuple, Union

import backtrader as bt
import numpy as np
import pandas as pd

from .base_agent import BaseAgent
from .backtest_agent import BacktestAgent
from .data_types import (BacktestSummary, MultipleOptimizeSummary,
                         OptimizeParameter, OptimizeSummary, StabilityType)


def get_backtest_summary(strat: bt.OptReturn) -> BacktestSummary:
    return BacktestSummary(
        parameters=deepcopy(strat.params.__dict__),
        return_analyzer=strat.analyzers.getbyname("return_analyzer"),
        trade_analyzer=strat.analyzers.getbyname("trade_analyzer")
    )


class SearchOptimalParameter:
    """A class that implements a search algorithm to find optimal parameter values for a strategy.

    First the algorithm tries to find a stable parameter interval, if it exists it picks the
    optimal parameter from the interval, if no stable parameter interval exists it uses the 
    default parameter or looks for peak performance

    Attributes:
        parameter_data (Sequence[Union[int, float]]): A sequence of parameter values.
        performance_data (Sequence[float]): A sequence of historical performance metrics.
        stability_type (StabilityType): The type of stability threshold.
        stability_threshold (float): The maximum difference between consecutive
            performance metrics to consider a region as stable.
        peak_search (bool): If True, the algorithm will look for peak performance if no stable
            parameter interval exists.
        default_param (Union[int, float]): The default parameter value to use if no stable
            parameter interval exists and peak_search is False.
        verbose (bool): If True, print out intermediate results.
    """
    def __init__(self,
                 parameter_data: Sequence[Union[int, float]],
                 performance_data: Sequence[float],
                 stability_type: StabilityType = StabilityType.ABSOLUTE_DEVIATION,
                 stability_threshold: float = 0.1,
                 peak_search: bool = False,
                 default_param: Union[int, float] = None,
                 verbose: bool = False) -> None:
        self.parameter_data = parameter_data
        self.performance_data = performance_data
        self.stability_type = stability_type
        self.stability_threshold = stability_threshold
        self.peak_search = peak_search
        self.default_param = default_param
        self.verbose = verbose

        self.stable_regions: List[Tuple[int, int]] = []
        self.optimal_param_value: Union[int, float] = None
        self.optimal_performance_metric: float = 0

    def log(self, text: str) -> None:
        if self.verbose:
            print(text)

    def find_stable_plateaus(self) -> List[Tuple[int, int]]:
        """Find stable performance plateaus in the given performance data."""
        stable_regions = []
        start_index = 0
        std_dev = np.std(self.performance_data)

        for i in range(1, len(self.performance_data) - 1):
            prev_diff = np.abs(self.performance_data[i] - self.performance_data[i - 1])
            next_diff = np.abs(self.performance_data[i + 1] - self.performance_data[i])

            if self.stability_type is StabilityType.ABSOLUTE_DEVIATION:
                if prev_diff <= self.stability_threshold and next_diff <= self.stability_threshold:
                    continue
            elif self.stability_type is StabilityType.PERCENTAGE_DEVIATION:
                prev_diff = np.abs((self.performance_data[i] - self.performance_data[i - 1]) / self.performance_data[i - 1])
                next_diff = np.abs((self.performance_data[i + 1] - self.performance_data[i]) / self.performance_data[i])
                if prev_diff <= self.stability_threshold and next_diff <= self.stability_threshold:
                    continue
            elif self.stability_type is StabilityType.STANDARD_DEVIATION:
                if prev_diff <= self.stability_threshold * std_dev and next_diff <= self.stability_threshold * std_dev:
                    continue
            
            if i - start_index > 1:
                stable_regions.append((start_index, i))
            start_index = i + 1

        if len(self.performance_data) - start_index > 1:
            stable_regions.append((start_index, len(self.performance_data) - 1))

        return stable_regions

    def search_optimal_parameter_from_plateaus(self, stable_region: Tuple[int, int]) -> Tuple[Union[int,float], float]:
        """Searches for the optimal parameter value within a stable plateau."""
        start_idx, end_idx = stable_region
        performance_data_region = self.performance_data[start_idx:end_idx]
        optimal_param_idx = np.argmax(performance_data_region) + start_idx
        optimal_param = self.parameter_data[optimal_param_idx]
        max_performance_metric = np.max(performance_data_region)
        return optimal_param, max_performance_metric

    def search_optimal_parameter_from_default(self) -> Tuple[Union[int,float], float]:
        """Searches for the optimal parameter value using the default parameter."""
        param_values = np.array(self.parameter_data)
        default_param_idx = np.where(param_values == self.default_param)[0][0]
        default_performance_metric = self.performance_data[default_param_idx]
        return self.default_param, default_performance_metric

    def search_optimal_parameter_from_peak(self) -> Tuple[Union[int,float], float]:
        """Searches for the optimal parameter value using the peak performance."""
        peak_performance_idx = np.argmax(self.performance_data)
        optimal_param = self.parameter_data[peak_performance_idx]
        peak_performance_metric = self.performance_data[peak_performance_idx]
        return optimal_param, peak_performance_metric

    def search(self) -> None:
        """Public interface to search for optimal parameter value."""
        for param, metric in zip(self.parameter_data, self.performance_data):
            format_param = f"{float(param):.2f}" if isinstance(param, float) else param
            self.log(f"{format_param} --> {metric:.4f}")

        self.stable_regions = self.find_stable_plateaus()

        if self.stable_regions:
            self.log(f"Stable regions found: {self.stable_regions}")
            for region in self.stable_regions:
                param, metric = self.search_optimal_parameter_from_plateaus(region)
                if metric > self.optimal_performance_metric:
                    self.optimal_param_value = param
                    self.optimal_performance_metric = metric
        else:
            self.log(f"No stable regions found")
            if self.peak_search:
                self.optimal_param_value, self.optimal_performance_metric = self.search_optimal_parameter_from_peak()
            else:
                self.optimal_param_value, self.optimal_performance_metric = self.search_optimal_parameter_from_default()
            
        self.log(f"Optimal parameter: {self.optimal_param_value}")
        self.log(f"Optimal performance metric: {self.optimal_performance_metric:.4f}")



class OptimizeAgent(BaseAgent):
    """A class that provides a public interface to optimize a strategy"""

    def run(self,
            params: List[OptimizeParameter],
            target_function: str = "pessimistic_return_ratio",
            stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
            stability_threshold: float = 0.1,
            peak_search: bool = False,
            verbose: bool = False) -> MultipleOptimizeSummary:
        """Run optimization with given parameters"""
        # Optimize one parameter at a time, get the optimal parameter and store it for the next optimization
        optimal_params = {}
        optimized_summary = []
        for param in params:
            updated_param = deepcopy(param)
            updated_param.other_params.update(optimal_params)
            self.log(f"Optimizing {updated_param.name}...", verbose)
            self.log(f"Scan range: {updated_param.scan_range}", verbose)
            self.log(f"Other parameters: {updated_param.other_params}", verbose)
            summary = self.optimize(
                param=updated_param,
                target_function=target_function,
                stability_type=stability_type,
                stability_threshold=stability_threshold,
                peak_search=peak_search,
                verbose=verbose
            )
            optimal_params[summary.optimized_param_name] = summary.optimal_param_value
            optimized_summary.append(summary)
            self.log(f"Current optimal params: {optimal_params}\n", verbose)

        # Test the optimal parameter combination again
        self.log("Testing optimal parameter combination...", verbose)
        default_strat_params = deepcopy(self.default_strat_params)
        default_strat_params.update(optimal_params)
        backtest_agent = BacktestAgent(
            ticker=self.ticker,
            filepath=self.filepath,
            from_date=self.from_date,
            to_date=self.to_date,
            data_class=self.data_class,
            strategy_class=self.strategy_class,
            initial_capital=self.initial_capital,
            commission=self.commission,
            leverage=self.leverage,
            annualized_factor=self.annualized_factor,
            **default_strat_params
        )
        backtest_summary = backtest_agent.run()
        self.log("Optimization complete!", verbose)

        # Create a summary of the optimization results
        summary = MultipleOptimizeSummary(
            optimized_params=params,
            optimized_summary=optimized_summary,
            optimal_params=optimal_params,
            optimal_model=backtest_summary
        )

        return summary

    def optimize(self,
                 param: OptimizeParameter,
                 target_function: str = "pessimistic_return_ratio",
                 stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
                 stability_threshold: float = 0.1,
                 peak_search: bool = False,
                 verbose: bool = False) -> OptimizeSummary:
        """Optimize a single parameter"""
        # Validate and update strategy parameters
        param.validate_parameters()
        strat_params = self.update_strat_params(**param.strategy_params)

        # Initialize backtest engine
        cerebro = self.initialize_cerebro()

        # Add strategy
        cerebro.optstrategy(self.strategy_class, **strat_params)

        # Run optimization
        results = cerebro.run(tradehistory=True)

        # get backtest results
        bt_results = [get_backtest_summary(res[0]) for res in results]

        # search optimal parameter
        search_optimal_param = SearchOptimalParameter(
            parameter_data=param.scan_range,
            performance_data=[res.key_stats[target_function] for res in bt_results],
            stability_type=stability_type,
            stability_threshold=stability_threshold,
            peak_search=peak_search,
            default_param=param.default,
            verbose=verbose
        )
        search_optimal_param.search()

        summary = OptimizeSummary(
            optimized_param_name=param.name,
            optimized_param_range=param.scan_range,
            backtest_results=bt_results,
            target_function=target_function,
            stable_regions=search_optimal_param.stable_regions,
            optimal_param_value=search_optimal_param.optimal_param_value,
            optimal_performance_metric=search_optimal_param.optimal_performance_metric
        )

        return summary