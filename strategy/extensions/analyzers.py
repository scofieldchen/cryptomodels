from copy import deepcopy
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from backtrader import Analyzer, num2date
from backtrader.analyzers import TimeReturn
from ffn import PerformanceStats

DEFAULT_TRADE_STATS = {
    "total_trades": 0,
    "winning_trades": 0,
    "losing_trades": 0,
    "winning_ratio": 0.0,
    "profit_factor": 0.0,
    "pessimistic_return_ratio": 0.0,
    "total_pnl": 0.0,
    "total_comm": 0.0,
    "net_pnl": 0.0,
    "avg_trades": 0.0,
    "avg_winning": 0.0,
    "avg_losing": 0.0,
    "ratio_avg_win_loss": 0.0,
    "largest_winning": 0.0,
    "largest_losing": 0.0,
    "longest_winning_streak": 0,
    "longest_losing_streak": 0,
    "max_duration_in_days": 0.0,
    "avg_duration_in_days": 0.0,
    "max_position_value": 0.0,
    "avg_position_value": 0.0,
    "max_position_amount": 0.0,
    "avg_position_amount": 0.0,
}


class ReturnAnalyzer(Analyzer):
    """Calculate return-based metrics"""

    params = (("initial_capital", 10000), ("annualized_factor", 365))

    def __init__(self) -> None:
        self.timereturn = TimeReturn()

    def stop(self) -> None:
        """Generate analysis after backtest has been completed"""
        timereturn_data = self.timereturn.get_analysis()
        rets = pd.Series(timereturn_data.values(), index=timereturn_data.keys())
        self.equity_curve = self.p.initial_capital * (1 + rets).cumprod()
        self.perf_stats = PerformanceStats(
            self.equity_curve, 0.0, self.p.annualized_factor
        )

    def get_analysis(self):
        """Return analysis results"""
        return {
            "equity_curve": self.equity_curve,
            "performance_stats": self.perf_stats,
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
            "worst_year": self.perf_stats.worst_year,
        }


class TradeAnalyzer(Analyzer):
    """Calculate trade-based metrics, must set cerebro.run(tradehistory=True)"""

    def __init__(self) -> None:
        self.trades = []

        self.max_adverse_price = None
        self.max_favorable_price = None

    def notify_trade(self, trade) -> None:
        if not trade.isclosed:
            return

        side = "long" if trade.history[0].event.size > 0 else "short"
        entry_price = trade.history[len(trade.history) - 1].status.price
        exit_price = trade.history[len(trade.history) - 1].event.price

        size = value = 0.0
        for record in trade.history:
            if abs(size) < abs(record.status.size):
                size = record.status.size
                value = record.status.value

        self.trades.append(
            {
                "ticker": trade.data._name,
                "side": side,
                "entry_price": entry_price,
                "exit_price": exit_price,
                "size": size,
                "value": value,
                "commission": trade.commission,
                "trade_pnl": trade.pnl,
                "net_pnl": trade.pnlcomm,
                "entry_time": num2date(trade.dtopen),
                "exit_time": num2date(trade.dtclose),
                "max_adverse_price": self.max_adverse_price,
                "max_favorable_price": self.max_favorable_price,
            }
        )

    def next(self):
        pos = self.strategy.position.size
        if pos > 0:
            self._update_long_max_adverse_price()
            self._update_long_max_favorable_price()
        elif pos < 0:
            self._update_short_max_adverse_price()
            self._update_short_max_favorable_price()
        else:
            self.max_adverse_price = None
            self.max_favorable_price = None

    def _update_long_max_adverse_price(self):
        if self.max_adverse_price is None:
            self.max_adverse_price = self.data.low[0]
        if self.data.low[0] < self.max_adverse_price:
            self.max_adverse_price = self.data.low[0]

    def _update_short_max_adverse_price(self):
        if self.max_adverse_price is None:
            self.max_adverse_price = self.data.high[0]
        if self.data.high[0] > self.max_adverse_price:
            self.max_adverse_price = self.data.high[0]

    def _update_long_max_favorable_price(self):
        if self.max_favorable_price is None:
            self.max_favorable_price = self.data.high[0]
        if self.data.high[0] > self.max_favorable_price:
            self.max_favorable_price = self.data.high[0]

    def _update_short_max_favorable_price(self):
        if self.max_favorable_price is None:
            self.max_favorable_price = self.data.low[0]
        if self.data.low[0] < self.max_favorable_price:
            self.max_favorable_price = self.data.low[0]

    def stop(self) -> None:
        stats = deepcopy(DEFAULT_TRADE_STATS)
        self.trades_df = pd.DataFrame.from_records(self.trades)

        if self.trades_df.empty:
            self.stats = stats
            self.long_stats = stats
            self.short_stats = stats
        else:
            self.stats = calculate_trade_stats(self.trades_df)
            long_trades = self.trades_df.query("side == 'long'")
            if long_trades.empty:
                self.long_stats = stats
            else:
                self.long_stats = calculate_trade_stats(long_trades)
            short_trades = self.trades_df.query("side == 'short'")
            if short_trades.empty:
                self.short_stats = stats
            else:
                self.short_stats = calculate_trade_stats(short_trades)

    def get_analysis(self) -> Dict[str, Any]:
        return {
            "trades": self.trades_df,
            "stats": self.stats,
            "long_stats": self.long_stats,
            "short_stats": self.short_stats,
        }


def calculate_trade_stats(trades: pd.DataFrame) -> Dict[str, Any]:
    """Calculate trade-based metrics from trades DataFrame"""
    total_trades = len(trades)
    is_winning = trades["net_pnl"] > 0
    winning_trades_netpnl = trades["net_pnl"][is_winning]
    losing_trades_netpnl = trades["net_pnl"][~is_winning]
    winning_trades = sum(is_winning)
    losing_trades = total_trades - winning_trades
    winning_ratio = winning_trades / total_trades

    total_profit = winning_trades_netpnl.sum()
    total_loss = losing_trades_netpnl.sum()
    try:
        profit_factor = abs(total_profit / total_loss)
    except ZeroDivisionError:
        profit_factor = float("inf")

    prr = calculate_prr(trades["net_pnl"])

    total_pnl = trades["trade_pnl"].sum()
    total_comm = trades["commission"].sum()
    net_pnl = trades["net_pnl"].sum()
    avg_trades = trades["net_pnl"].mean()
    avg_winning = winning_trades_netpnl.mean()
    avg_losing = losing_trades_netpnl.mean()
    try:
        ratio_avg_win_loss = abs(avg_winning / avg_losing)
    except ZeroDivisionError:
        ratio_avg_win_loss = float("inf")
    largest_winning = winning_trades_netpnl.max()
    largest_losing = losing_trades_netpnl.min()

    duration = trades["exit_time"] - trades["entry_time"]
    duration_in_days = duration.dt.total_seconds() / (3600 * 24)

    targets = np.where(trades["net_pnl"] > 0, 1, 0)
    targets = np.where(trades["net_pnl"] < 0, -1, targets)
    longest_winning = find_largest_streak(targets, 1)
    longest_losing = find_largest_streak(targets, -1)

    stats = deepcopy(DEFAULT_TRADE_STATS)
    stats.update(
        {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "winning_ratio": winning_ratio,
            "profit_factor": profit_factor,
            "pessimistic_return_ratio": prr,
            "total_pnl": total_pnl,
            "total_comm": total_comm,
            "net_pnl": net_pnl,
            "avg_trades": avg_trades,
            "avg_winning": avg_winning,
            "avg_losing": avg_losing,
            "ratio_avg_win_loss": ratio_avg_win_loss,
            "largest_winning": largest_winning,
            "largest_losing": largest_losing,
            "longest_winning_streak": longest_winning,
            "longest_losing_streak": longest_losing,
            "max_duration_in_days": duration_in_days.max(),
            "avg_duration_in_days": duration_in_days.mean(),
            "max_position_value": trades["value"].abs().max(),
            "avg_position_value": trades["value"].abs().mean(),
            "max_position_amount": trades["size"].abs().max(),
            "avg_position_amount": trades["size"].abs().mean(),
        }
    )

    return stats


def calculate_prr(netpnl: pd.Series) -> float:
    """Calculate the Pessimistic Return Ratio (PRR) of a strategy. The function
    takes into account the distribution of winning and losing trades,
    penalizing strategies with a higher number of losing trades, and providing
    a more conservative estimate of the strategy's performance.

    Args:
        netpnl (pd.Series): The net profit and loss of the strategy.

    Returns:
        float: The Pessimistic Return Ratio (PRR) of the strategy.
    """
    winning_trades = netpnl[netpnl > 0]
    losing_trades = netpnl[netpnl < 0]

    num_winning_trades = len(winning_trades)
    num_losing_trades = len(losing_trades)

    # the strategy needs to have at least 5 trades to be considered
    if num_winning_trades < 2 or (num_winning_trades + num_losing_trades) < 5:
        return 0

    w_fac = 1 / np.sqrt(num_winning_trades)
    l_fac = 1 / np.sqrt(num_losing_trades)

    win_total = winning_trades.sum()
    loss_total = abs(losing_trades.sum())

    # remove possible outlier wins/losses
    if num_losing_trades > 1:
        win_total -= winning_trades.nlargest(1).mean()
        loss_total -= losing_trades.nsmallest(1).mean()

    prr = (1 - w_fac) / (1 + l_fac) * (1 + win_total) / (1 + loss_total)
    return prr


def find_largest_streak(nums: List[int], target: int) -> int:
    """Find largest streak of target number in nums list"""
    largest_streak = 0
    current_streak = 0
    for x in nums:
        if x == target:
            current_streak += 1
            largest_streak = max(largest_streak, current_streak)
        else:
            current_streak = 0
    return largest_streak
