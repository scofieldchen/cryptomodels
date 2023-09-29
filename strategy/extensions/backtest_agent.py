from .base_agent import BaseAgent
from .data_types import BacktestSummary


class BacktestAgent(BaseAgent):
    """A class that provides a public interface to backtest a strategy"""

    def run(self, **kwargs) -> BacktestSummary:
        """Runs a backtest with the given strategy parameters, or with default parameters if none are given"""
        # Update strategy parameters
        strat_params = self.update_strat_params(**kwargs)

        # Initialize backtest engine
        cerebro = self.initialize_cerebro()

        # Add strategy
        cerebro.addstrategy(self.strategy_class, **strat_params)

        # Run backtest
        results = cerebro.run(tradehistory=True)

        # Create a summary of the backtest results
        summary = BacktestSummary(
            parameters=strat_params,
            return_analyzer=results[0].analyzers.getbyname("return_analyzer"),
            trade_analyzer=results[0].analyzers.getbyname("trade_analyzer"),
        )

        return summary
