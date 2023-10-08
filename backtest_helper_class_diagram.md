```mermaid
---
title: Backtest Helper
---
classDiagram
namespace CoreFunctions {
    class backtest_strategy {
        config: BacktestConfig
    }
    class optimize_parameter {
        config: BacktestConfig
        optimized_parameter: OptimizedParameter
    }
}
    class BacktestConfig{
        - ticker: str
        - filepath: str
        - from_date: dt.datetime
        - to_date: dt.datetime
        - data_class: GenericCSVData
        - strategy_class: Strategy
        - initial_capital: float = 10000.0
        - commission: float = 0.0
        - leverage: int = 1
        - annualized_factor: int = 365
    }
    class BacktestResult{
        - parameters: dict
        - return_analyzer: ReturnAnalyzer
        - trade_analyzer: TradeAnalyzer
        + equity_curve() pd.Series
        + final_capital() float
        + performance_stats() PerformanceStats
        + return_stats() pd.Series
        + trades() pd.DataFrame
        + trade_stats() pd.DataFrame
        + key_stats() pd.Series
    }
    class OptimizedParameter{
        - name: str
        - default: int | float
        - start: int | float
        - end: int | float
        - step: int | float
        - dtype: int | float
        - other_params: dict
        + scan_range() list
        + strategy_params() dict
        + validate_parameters()
    }
    class ParameterOptimizationResult{
        - optimized_parameter: OptimizedParameter
        - backtest_results: List[BacktestResult]
        - target_function: str
        - stable_regions: List
        - optimal_param_value: int | float
        - optimal_performance_metric: float
        + stats_table() pd.DataFrame
        + equity_curves() pd.DataFrame
        + plot_optimal_parameter()
    }
    BacktestResult --* ParameterOptimizationResult: Composition
    OptimizedParameter --* ParameterOptimizationResult: Composition
```