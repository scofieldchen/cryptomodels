from .base_agent import BaseAgent
from .data_types import BacktestSummary


class BacktestAgent(BaseAgent):
    """Public interface to backtest a strategy"""

    def run(self, **kwargs) -> BacktestSummary:
        """Run backtest with given strategy parameters, if not given, use default parameters"""
        # update strategy parameters
        strat_params = self.update_strat_params(**kwargs)

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # add strategy
        cerebro.addstrategy(self.strategy_class, **strat_params)

        # run strategy
        res = cerebro.run(tradehistory=True)

        return BacktestSummary(
            parameters=strat_params,
            return_analyzer=res[0].analyzers.getbyname("return_analyzer"),
            trade_analyzer=res[0].analyzers.getbyname("trade_analyzer"),
        )
