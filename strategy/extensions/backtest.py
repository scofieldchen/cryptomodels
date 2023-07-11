import datetime as dt
import itertools
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Dict, Type, List

import pandas as pd
import backtrader as bt
from backtrader import Strategy
from backtrader.feeds import GenericCSVData

from .performance.performance import PerformanceAnalyzer
from .performance.trade_list import TradeList


@dataclass
class BacktestResult:
    equity_curve: pd.Series
    return_stats: pd.DataFrame
    trade_stats: pd.DataFrame
    trades: pd.DataFrame
    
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
    def key_stats(self) -> Dict[str, Any]:
        strat_return_stats = self.return_stats["strategy"]
        all_trade_stats = self.trade_stats["all"]
        return dict(
            total_return=strat_return_stats['total_return'],
            sharpe=strat_return_stats['sharpe'],
            cagr=strat_return_stats['cagr'],
            max_drawdown=strat_return_stats['max_drawdown'],
            total_trades=all_trade_stats["total_closed_trades"],
            win_rate=all_trade_stats['percent_profitable'],
            avg_winning_to_losing=all_trade_stats['ratio_avg_winning_losing'],
            profit_factor=self.profit_factor
        )
    
    
@dataclass
class OptResult:
    optimized_params: List[Dict[str, Any]]
    backtest_results: List[BacktestResult]
    
    @property
    def stats_table(self):
        stats = [{**params, **res.key_stats} for params,res in zip(
            self.optimized_params, self.backtest_results)]
        return pd.DataFrame.from_records(stats)
    
    @property
    def equity_table(self):
        cols = [dict_to_str(params) for params in self.optimized_params]
        table = pd.concat([res.equity_curve for res in self.backtest_results], axis=1)
        table.columns = cols
        return table
    
    
def dict_to_str(d) -> str:
    key_value_list = [k + "=" + str(v) for k,v in d.items()]
    return ",".join(key_value_list)
    
    
def backtest_strategy(ticker: str,
                      filepath: str,
                      from_date: dt.datetime,
                      to_date: dt.datetime,
                      data_class: Type[GenericCSVData],
                      strategy_class: Type[Strategy],
                      initial_capital: float = 10000.0,
                      commission: float = 0.001,
                      leverage: int = 2,
                      annualized_factor: int = 365,
                      return_cerebro: bool = False,
                      **kwargs: Any) -> BacktestResult:
    # backtest engine
    cerebro = bt.Cerebro()

    # account settings
    cerebro.broker.set_cash(initial_capital)
    cerebro.broker.set_shortcash(False)
    cerebro.broker.setcommission(commission=commission, leverage=leverage)

    # add datafeed
    data = data_class(dataname=filepath, fromdate=from_date, todate=to_date)
    cerebro.adddata(data, name=ticker)

    # add strategy
    cerebro.addstrategy(strategy_class, **kwargs)

    # add analyzer
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name="return_analyzer")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trade_analyzer")
    cerebro.addanalyzer(TradeList, _name="trades")

    # run strategy
    res = cerebro.run(tradehistory=True)
    
    # get performance analyzer
    strat = res[0]
    trades = strat.analyzers.getbyname("trades")
    analyzer = PerformanceAnalyzer(
        trade_analyzer=strat.analyzers.getbyname("trade_analyzer"),
        rets_analyzer=strat.analyzers.getbyname("return_analyzer"),
        initial_capital=initial_capital,
        annualization_factor=annualized_factor
    )
    
    bt_res = BacktestResult(
        equity_curve=analyzer.perf.prices,
        return_stats=analyzer.analyze_returns(),
        trade_stats=analyzer.analyze_trades(),
        trades=pd.DataFrame.from_records(trades.get_analysis())
    )
    
    if return_cerebro:
        return cerebro, bt_res
    
    return bt_res


def optimize_strategy(ticker: str,
                      filepath: str,
                      from_date: dt.datetime,
                      to_date: dt.datetime,
                      data_class: Type[GenericCSVData],
                      strategy_class: Type[Strategy],
                      initial_capital: float = 10000.0,
                      commission: float = 0.001,
                      leverage: int = 2,
                      annualized_factor: int = 365,
                      **kwargs: Any) -> OptResult:
    # identify optimized and constant params
    opt_params = {}
    const_params = {}
    for k,v in kwargs.items():
        if not isinstance(v, str) and hasattr(v, "__iter__"):
            opt_params.update({k:v})
        else:
            const_params.update({k:v})
    
    # combination of optimized parameters
    keys, values = zip(*opt_params.items())
    opt_params_combination = [dict(zip(keys, v)) for v in itertools.product(*values)]

    # backtest strategy
    opt_params_list = []
    results_list = []
    for opt_params in opt_params_combination:
        params = deepcopy(const_params)
        params.update(opt_params)
        try:
            res = backtest_strategy(
                ticker, filepath, from_date, to_date,
                data_class, strategy_class, initial_capital, commission,
                leverage, annualized_factor, False, **params
            )
        except Exception:  # ignore invalid param combos
            pass
        else:
            opt_params_list.append(opt_params)
            results_list.append(res)
        
    return OptResult(opt_params_list, results_list)