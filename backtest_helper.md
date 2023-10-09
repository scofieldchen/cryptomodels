## Core Functions

```mermaid
classDiagram
    class BacktestHelper {
        + backtest_strategy(config: BacktestConfig) BacktestResult
        + optimize_parameter(config: BacktestConfig, param: OptimizedParameter) ParameterOptimizationResult
        + robust_backtest_strategy(config: TrainTestBacktestConfig) TrainTestBacktestResult
        + robust_optimize_parameter(config: TrainTestBacktestConfig param: OptimizedParameter) TrainTestOptimizationResult
    }
```

```mermaid
classDiagram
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
    class TrainTestBacktestConfig {
        - ticker: str
        - filepath: str
        - train_from_date: datetime
        - train_to_date: datetime
        - test_from_date: datetime
        - test_to_date: datetime
        - data_class: GenericCSVData
        - strategy_class: Strategy
        - initial_capital: float = 10000.0
        - commission: float = 0.0
        - leverage: int = 1
        - annualized_factor: int = 365
    }
    class TrainTestBacktestResult {
        - train_backtest_result: BacktestResult
        - test_backtest_result: BacktestResult
        + plot_equity_curve()
        + train_test_stats()
    }
    class TrainTestOptimizationResult {
        - optimized_parameter: OptimizedParameter
        - train_backtest_result: BacktestResult
        - train_optimization_result: ParameterOptimizationResult
        - test_backtest_result: BacktestResult
        + plot_equity_curve()
        + plot_optimal_parameter()
        + train_test_stats()
    }
    
    BacktestResult --* ParameterOptimizationResult: Composition
    OptimizedParameter --* ParameterOptimizationResult: Composition

    BacktestResult --* TrainTestBacktestResult: Composition

    BacktestResult --* TrainTestOptimizationResult: Composition
    OptimizedParameter --* TrainTestOptimizationResult: Composition
    ParameterOptimizationResult --* TrainTestOptimizationResult: Composition
```
