import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple, Type, Union

import backtrader as bt
import numpy as np
import pandas as pd
from backtrader import Strategy
from backtrader.feeds import GenericCSVData
from ffn.core import PerformanceStats

from .performance.trade_list import TradeList


def get_trade_stats(trades: Dict[str, float]) -> Dict[str, float]:
    try:
        percent_profitable = trades.won.total / trades.total.closed
    except ZeroDivisionError:
        percent_profitable = np.nan
    
    try:
        ratio_avg_winning_losing = abs(trades.won.pnl.average / trades.lost.pnl.average)
    except ZeroDivisionError:
        ratio_avg_winning_losing = np.nan
    
    return {
        "net_profit": trades.pnl.net.total,
        "commission": trades.pnl.gross.total - trades.pnl.net.total,
        "total_closed_trades": trades.total.closed,
        "total_open_trades": trades.total.open,
        "number_winning_trades": trades.won.total,
        "number_losing_trades": trades.lost.total,
        "percent_profitable": percent_profitable,
        "avg_trade": trades.pnl.net.average,
        "avg_winning_trade": trades.won.pnl.average,
        "avg_losing_trade": trades.lost.pnl.average,
        "ratio_avg_winning_losing": ratio_avg_winning_losing,
        "largest_winning": trades.won.pnl.max,
        "largest_losing": trades.lost.pnl.max,
        "avg_bars_in_trades": trades.len.average,
        "avg_bars_in_winning_trades": trades.len.won.average,
        "avg_bars_in_losing_trades": trades.len.lost.average,
        "longest_winning_streak": trades.streak.won.longest,
        "longest_losing_streak": trades.streak.lost.longest
    }


def get_long_trade_stats(trades: Dict[str, float]) -> Dict[str, float]:
    try:
        percent_profitable = trades.long.won / trades.long.total
    except ZeroDivisionError:
        percent_profitable = np.nan
    
    try:
        ratio_avg_winning_losing = abs(trades.long.pnl.won.average / trades.long.pnl.lost.average)
    except ZeroDivisionError:
        ratio_avg_winning_losing = np.nan
    
    return {
        "net_profit": trades.long.pnl.total,
        "commission": np.nan,
        "total_closed_trades": trades.long.total,
        "total_open_trades": np.nan,
        "number_winning_trades": trades.long.won,
        "number_losing_trades": trades.long.lost,
        "percent_profitable": percent_profitable,
        "avg_trade": trades.long.pnl.average,
        "avg_winning_trade": trades.long.pnl.won.average,
        "avg_losing_trade": trades.long.pnl.lost.average,
        "ratio_avg_winning_losing": ratio_avg_winning_losing,
        "largest_winning": trades.long.pnl.won.max,
        "largest_losing": trades.long.pnl.lost.max,
        "avg_bars_in_trades": trades.len.long.average,
        "avg_bars_in_winning_trades": trades.len.long.won.average,
        "avg_bars_in_losing_trades": trades.len.long.lost.average,
        "longest_winning_streak": np.nan,
        "longest_losing_streak": np.nan
    }


def get_short_trade_stats(trades: Dict[str, float]) -> Dict[str, float]:
    try:
        percent_profitable = trades.short.won / trades.short.total
    except ZeroDivisionError:
        percent_profitable = np.nan
        
    try:
        ratio_avg_winning_losing = abs(trades.short.pnl.won.average / trades.short.pnl.lost.average)
    except ZeroDivisionError:
        ratio_avg_winning_losing = np.nan
    
    return {
        "net_profit": trades.short.pnl.total,
        "commission": np.nan,
        "total_closed_trades": trades.short.total,
        "total_open_trades": np.nan,
        "number_winning_trades": trades.short.won,
        "number_losing_trades": trades.short.lost,
        "percent_profitable": percent_profitable,
        "avg_trade": trades.short.pnl.average,
        "avg_winning_trade": trades.short.pnl.won.average,
        "avg_losing_trade": trades.short.pnl.lost.average,
        "ratio_avg_winning_losing": ratio_avg_winning_losing,
        "largest_winning": trades.short.pnl.won.max,
        "largest_losing": trades.short.pnl.lost.max,
        "avg_bars_in_trades": trades.len.short.average,
        "avg_bars_in_winning_trades": trades.len.short.won.average,
        "avg_bars_in_losing_trades": trades.len.short.lost.average,
        "longest_winning_streak": np.nan,
        "longest_losing_streak": np.nan
    }


@dataclass
class BacktestResult:
    """Store and analyze the results of a backtest run."""
    parameters: Dict[str, Any]
    return_analyzer: bt.analyzers.timereturn.TimeReturn = field(repr=False)
    trade_analyzer: bt.analyzers.TradeAnalyzer = field(repr=False)
    trade_list: TradeList = field(repr=False)
    initial_capital: float = field(default=10000.0, repr=False)
    annualization_factor: int = field(default=365, repr=False)
    
    # cached properties
    _trades: pd.DataFrame = field(default=None, init=False, repr=False)
    _trade_stats: pd.DataFrame = field(default=None, init=False, repr=False)
    _return_stats: pd.Series = field(default=None, init=False, repr=False)
    _perf_stats: PerformanceStats = field(default=None, init=False, repr=False)
    _key_stats: pd.Series = field(default=None, init=False, repr=False)
    _profit_factor: float = field(default=None, init=False, repr=False)
    _equity_curve: pd.Series = field(default=None, init=False, repr=False)

    @property
    def trades(self) -> pd.DataFrame:
        if self._trades is None:
            self._trades = pd.DataFrame.from_records(self.trade_list.get_analysis())
        return self._trades

    @property
    def perf_stats(self) -> PerformanceStats:
        if self._perf_stats is None:
            analyzer_data = self.return_analyzer.get_analysis()
            rets = pd.Series(analyzer_data.values(), index=analyzer_data.keys())
            equity = self.initial_capital * (1+rets).cumprod()
            self._perf_stats = PerformanceStats(equity, 0.0, self.annualization_factor)
        return self._perf_stats
    
    @property
    def trade_stats(self) -> pd.DataFrame:
        if self._trade_stats is None:
            analyzer_data = self.trade_analyzer.get_analysis()
            self._trade_stats = pd.concat({
                "all": pd.Series(get_trade_stats(analyzer_data)),
                "long": pd.Series(get_long_trade_stats(analyzer_data)),
                "short": pd.Series(get_short_trade_stats(analyzer_data))
            }, axis=1)
        return self._trade_stats
    
    @property
    def return_stats(self) -> pd.Series:
        if self._return_stats is None:
            self._return_stats = pd.Series({
                "total_return": self.perf_stats.total_return,
                "sharpe": self.perf_stats.daily_sharpe,
                "sortino": self.perf_stats.daily_sortino,
                "calmar": self.perf_stats.calmar,
                "cagr": self.perf_stats.cagr,
                "max_drawdown": self.perf_stats.max_drawdown,
                "avg_drawdown": self.perf_stats.avg_drawdown,
                "avg_drawdown_days": self.perf_stats.avg_drawdown_days,
                "best_day": self.perf_stats.best_day,
                "best_month": self.perf_stats.best_month,
                "best_year": self.perf_stats.best_year,
                "worst_day": self.perf_stats.worst_day,
                "worst_month": self.perf_stats.worst_month,
                "worst_year": self.perf_stats.worst_year
            })
        return self._return_stats
    
    @property
    def profit_factor(self) -> float:
        is_winning = self.trades["pnl"] > 0
        total_profit = sum(self.trades["pnl"][is_winning])
        total_losses = sum(self.trades["pnl"][~is_winning])
        try:
            return abs(total_profit/total_losses)
        except ZeroDivisionError:
            return float("inf")
    
    @property
    def key_stats(self) -> pd.Series:
        trade_stats = self.trade_stats["all"]
        return pd.Series(dict(
            total_return=self.return_stats['total_return'],
            sharpe=self.return_stats['sharpe'],
            cagr=self.return_stats['cagr'],
            max_drawdown=self.return_stats['max_drawdown'],
            total_trades=trade_stats["total_closed_trades"],
            win_rate=trade_stats['percent_profitable'],
            avg_winning_to_losing=trade_stats['ratio_avg_winning_losing'],
            profit_factor=self.profit_factor
        ))
    
    @property
    def equity_curve(self) -> pd.Series:
        if self._equity_curve is None:
            self._equity_curve = self.perf_stats.prices
        return self._equity_curve
    
    @property
    def daily_equity_curve(self) -> pd.Series:
        return self.equity_curve.asfreq("D", method="ffill", normalize=True)
    

@dataclass
class OptimizationResult:
    """Container class to store the results of an optimization run."""
    optimized_parameters: Dict[str, Any]
    stats_table: pd.DataFrame
    equity_curves: pd.DataFrame


class BacktestOperator:
    """Public interface for backtest and optimize strategy
    
    Args:
        ticker (str): ticker of the asset
        filepath (str): filepath of the data
        from_date (dt.datetime): start date of the backtest
        to_date (dt.datetime): end date of the backtest
        data_class (Type[GenericCSVData]): data class
        strategy_class (Type[Strategy]): strategy class
        initial_capital (float, optional): initial capital. Defaults to 10000.0.
        commission (float, optional): commission rate. Defaults to 0.001. 0.001 means 0.1%.
        leverage (int, optional): leverage. Defaults to 1.
        annualized_factor (int, optional): annualized factor. Defaults to 365.
        **default_strat_params: default strategy parameters, could be overwritten by backtest and optimize
    """
    def __init__(self,
                 ticker: str,
                 filepath: str,
                 from_date: dt.datetime,
                 to_date: dt.datetime,
                 data_class: Type[GenericCSVData],
                 strategy_class: Type[Strategy],
                 initial_capital: float = 10000.0,
                 commission: float = 0.001,
                 leverage: int = 2,
                 annualized_factor: int = 365,
                 **default_strat_params) -> None:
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
    
    def backtest(self, **kwargs) -> BacktestResult:
        # update strategy parameters
        strat_params = self.default_strat_params.copy()
        strat_params.update(kwargs)

        # initialize backtest engine
        cerebro = self.initialize_cerebro()

        # add strategy
        cerebro.addstrategy(self.strategy_class, **strat_params)

        # run strategy
        res = cerebro.run(tradehistory=True)
        strat = res[0]

        return BacktestResult(
            parameters=deepcopy(strat.params.__dict__),
            return_analyzer=strat.analyzers.getbyname("return_analyzer"),
            trade_analyzer=strat.analyzers.getbyname("trade_analyzer"),
            trade_list=strat.analyzers.getbyname("trade_list"),
            initial_capital=self.initial_capital,
            annualization_factor=self.annualized_factor
        )

    def optimize(self, **kwargs) -> None:
        # # update strategy parameters
        # strat_params = self.default_strat_params.copy()
        # strat_params.update(kwargs)

        # # initialize backtest engine
        # cerebro = self.initialize_cerebro()

        # # optimize strategy
        # cerebro.optstrategy(self.strategy_class, **strat_params)

        # # run optimization
        # res = cerebro.run(tradehistory=True)

        # opt_results = []
        
        pass

    def initialize_cerebro(self) -> bt.Cerebro:
        # backtest engine
        cerebro = bt.Cerebro()

        # account settings
        cerebro.broker.set_cash(self.initial_capital)
        cerebro.broker.set_shortcash(False)
        cerebro.broker.setcommission(commission=self.commission, leverage=self.leverage)

        # add datafeed
        data = self.data_class(dataname=self.filepath, fromdate=self.from_date, todate=self.to_date)
        cerebro.adddata(data, name=self.ticker)

        # add analyzer
        cerebro.addanalyzer(bt.analyzers.TimeReturn, _name="return_analyzer")
        cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trade_analyzer")
        cerebro.addanalyzer(TradeList, _name="trade_list")

        return cerebro