import datetime as dt
from abc import ABC, abstractmethod
from copy import deepcopy
from typing import Any, Dict, Type

import backtrader as bt
from backtrader import Strategy
from backtrader.feeds import GenericCSVData

from .analyzers import ReturnAnalyzer, TradeAnalyzer


class BaseAgent(ABC):
    """Base class for storing and executing backtest or optimization tasks"""
    def __init__(self,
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
                 **default_strat_params):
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

    @abstractmethod
    def run(self):
        pass

    def log(self, text: str, verbose: bool = False) -> None:
        if verbose:
            print(text)

    def update_strat_params(self, **kwargs) -> Dict[str, Any]:
        strat_params = deepcopy(self.default_strat_params)
        strat_params.update(kwargs)
        return strat_params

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

        # add analyzer
        cerebro.addanalyzer(
            ReturnAnalyzer,
            _name="return_analyzer",
            annualized_factor=self.annualized_factor,
            initial_capital=self.initial_capital,
        )
        cerebro.addanalyzer(TradeAnalyzer, _name="trade_analyzer")

        return cerebro