from copy import deepcopy

from .backtest import get_backtest_result, get_cerebro, robust_backtest_strategy
from .data_types import (
    BacktestConfig,
    OptimizedParameter,
    ParameterOptimizationResult,
    TrainTestBacktestConfig,
    TrainTestParameterOptimizationResult,
)
from .search_algorithm import StabilityType, search_optimal_parameter
from .utils import log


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


def robust_optimize_parameter(
    config: TrainTestBacktestConfig,
    param: OptimizedParameter,
    target_function: str = "pessimistic_return_ratio",
    stability_type: StabilityType = StabilityType.PERCENTAGE_DEVIATION,
    stability_threshold: float = 0.1,
    peak_search: bool = False,
    verbose: bool = False,
) -> TrainTestParameterOptimizationResult:
    """Optimize single parameter on training set, find optimal parameter, then test on test set"""
    # Run optimization on training set
    log("Optimizing on training set...", verbose)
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
    train_optres = optimize_parameter(
        train_config,
        param,
        target_function=target_function,
        stability_type=stability_type,
        stability_threshold=stability_threshold,
        peak_search=peak_search,
        verbose=verbose,
    )

    # Update strategy parameters with optimal parameter value
    strat_params = deepcopy(param.strategy_params)
    strat_params[param.name] = train_optres.optimal_param_value
    log(f"Strategy parameters: {strat_params}", verbose)

    # Run backtest on train and test test
    log("Backtesting on training and testing set...", verbose)
    full_backtest_result = robust_backtest_strategy(config, **strat_params)

    # Create a summary of the optimization results
    result = TrainTestParameterOptimizationResult(
        train_backtest_result=full_backtest_result.train_backtest_result,
        train_optimization_result=train_optres,
        test_backtest_result=full_backtest_result.test_backtest_result,
    )
    log("Done!", verbose)

    return result
