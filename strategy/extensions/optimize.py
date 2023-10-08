from .backtest import get_cerebro, get_backtest_result
from .data_types import (
    BacktestConfig,
    ParameterOptimizationResult,
    OptimizedParameter,
)
from .search_algorithm import StabilityType, search_optimal_parameter


def optimize_parameter(
    config: BacktestConfig,
    param: OptimizedParameter,
    target_function: str = "pessimistic_return_ratio",
    stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
    stability_threshold: float = 0.1,
    peak_search: bool = False,
    verbose: bool = False,
) -> ParameterOptimizationResult:
    """Optimize a single parameter, try to find the optimal parameter value"""
    # Run optimization
    param.validate_parameters()
    cerebro = get_cerebro(config)
    cerebro.optstrategy(config.strategy_class, **param.strategy_params)
    results = cerebro.run(tradehistory=True)

    # Get all backtest results
    bt_results = [get_backtest_result(res[0]) for res in results]

    # Search optimal parameter
    (
        stable_regions,
        optimal_param_value,
        optimal_performance_metric,
    ) = search_optimal_parameter(
        parameter_data=param.scan_range,
        performance_data=[res.key_stats[target_function] for res in bt_results],
        stability_type=stability_type,
        stability_threshold=stability_threshold,
        peak_search=peak_search,
        default_param=param.default,
        verbose=verbose,
    )

    # Create a summary of the optimization results
    result = ParameterOptimizationResult(
        optimized_parameter=param,
        backtest_results=bt_results,
        target_function=target_function,
        stable_regions=stable_regions,
        optimal_param_value=optimal_param_value,
        optimal_performance_metric=optimal_performance_metric,
    )

    return result


def optimize_strategy():
    """Optimize a strategy, try to find the optimal parameter combination"""
    raise NotImplementedError
