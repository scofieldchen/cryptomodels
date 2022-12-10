from typing import Optional

import backtrader as bt
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from ffn.core import PerformanceStats
from matplotlib.ticker import PercentFormatter


class PerformanceAnalyzer:
    """
    Decorator of backtrader built-in analyzers
     - Return analysis
     - Drawdown analysis
     - Trade analysis
     - Useful plots
    """
    def __init__(self,
                 trade_analyzer: bt.Analyzer,
                 rets_analyzer: bt.Analyzer,
                 benchmark_rets_analyzer: Optional[bt.Analyzer] = None,
                 initial_capital: float = 10000.,
                 annualization_factor: int = 365) -> None:
        self.trade_analyzer = trade_analyzer
        self.rets_analyzer = rets_analyzer
        self.benchmark_rets_analyzer = benchmark_rets_analyzer
        self.initial_capital = initial_capital
        self.annualization_factor = annualization_factor
        
        self.perf = self._get_perf_stats(self.rets_analyzer)
        
        if self.benchmark_rets_analyzer:
            self.benchmark_perf = self._get_perf_stats(self.benchmark_rets_analyzer)
        else:
            self.benchmark_perf = None
    
    def analyze_trades(self) -> pd.DataFrame:
        """
        Calculate performance metrics based on closed trades
        """
        res = self.trade_analyzer.get_analysis()
        metrics_all = self._analyze_all_trades(res)
        metrics_long = self._analyze_long_trades(res)
        metrics_short = self._analyze_short_trades(res)
        return pd.concat({
            "all": pd.Series(metrics_all),
            "long": pd.Series(metrics_long),
            "short": pd.Series(metrics_short)
        }, axis=1)
        
    def _analyze_all_trades(self, trades: dict[str, float]) -> dict[str, float]:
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
    
    def _analyze_long_trades(self, trades: dict[str, float]) -> dict[str, float]:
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
    
    def _analyze_short_trades(self, trades: dict[str, float]) -> dict[str, float]:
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
    
    def analyze_returns(self):
        """
        Calculate fundamental return-based metrics for strategy and benchmark
        """
        strat = self._get_core_rets_metrics(self.perf)
        if self.benchmark_perf:
            benchmark = self._get_core_rets_metrics(self.benchmark_perf)
            return pd.DataFrame({
                "strategy": pd.Series(strat),
                "benchmark": pd.Series(benchmark)
            })
        else:
            strat = pd.Series(strat)
            return pd.DataFrame({"strategy": strat}, index=strat.index)
    
    def analyze_drawdown(self):
        """
        Display drawdown metrics for strategy
        """
        return self.perf.drawdown_details
    
    def analyze_strategy(self):
        """
        Display strategy performance
        """
        self.perf.display()
    
    def _get_perf_stats(self, rets_analyzer: bt.Analyzer) -> PerformanceStats:
        res = rets_analyzer.get_analysis()
        rets = pd.Series(res.values(), index=res.keys())
        equity = self.initial_capital * (1+rets).cumprod()
        return PerformanceStats(equity, 0.0, self.annualization_factor)
    
    def _get_core_rets_metrics(self, perf: PerformanceStats) -> dict[str, any]:
        return {
            "total_return": perf.total_return,
            "sharpe": perf.daily_sharpe,
            "sortino": perf.daily_sortino,
            "calmar": perf.calmar,
            "cagr": perf.cagr,
            "max_drawdown": perf.max_drawdown,
            "avg_drawdown": perf.avg_drawdown,
            "avg_drawdown_days": perf.avg_drawdown_days,
            "best_day": perf.best_day,
            "best_month": perf.best_month,
            "best_year": perf.best_year,
            "worst_day": perf.worst_day,
            "worst_month": perf.worst_month,
            "worst_year": perf.worst_year
        }
    
    def plot_equity_curves(self, figsize=(10, 6)):
        strat = self.perf.prices
        
        fig, ax = plt.subplots(figsize=figsize)
        sns.lineplot(x=strat.index, y=strat, label="Strategy", ax=ax)
        
        if self.benchmark_perf:
            benchmark = self.benchmark_perf.prices
            sns.lineplot(x=benchmark.index, y=benchmark, label="Benchmark", ax=ax)
        
        ax.set(title="Strategy equity curve")
        return ax
    
    def plot_cumulative_returns(self, figsize=(10, 6)):
        strat = self.perf.prices / self.initial_capital - 1
        
        fig, ax = plt.subplots(figsize=figsize)
        sns.lineplot(x=strat.index, y=strat, label="Strategy", ax=ax)
        
        if self.benchmark_perf:
            benchmark = self.benchmark_perf.prices / self.initial_capital - 1
            sns.lineplot(x=benchmark.index, y=benchmark, label="Benchmark", ax=ax)
        
        ax.set(title="Strategy cumulative returns")
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=1))
        
        return ax