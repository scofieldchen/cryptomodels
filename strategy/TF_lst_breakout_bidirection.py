import numpy as np
import backtrader as bt

from extensions.candle import CryptoCandleH1
from extensions.template_strategy import TemplateStrategy
from extensions.backtest import backtest_strategy, optimize_strategy
from extensions.indicators.ladder_supertrend import LadderSupertrend
from extensions.indicators.fisher import FisherTransform
from extensions.indicators.supertrend import SuperTrend


class LadderSupertrendBreakout(TemplateStrategy):
    """
    Trend following strategy based on ladder supertrend and fisher transform
    """
    params = (        
        ("lst_ma_type", "mean"),       # ladder supertrend, how to calculate ma, 'mean', 'high', 'median'
        ("lst_period", 20),            # ladder supertrend, lookback period
        ("lst_multiplier", 2.0),       # ladder supertrend, volatility multiplier
        
        ("enable_timing", False),      # if enable timimg, ladder supertrend acted as trend filter
        ("signal_mode", "fisher_cross_signal"),  # 'fisher_cross_signal', 'fisher_cross_threshold', 'supertrend'
        ("st_period", 10),             # conventional supertrend, lookback period
        ("st_multiplier", 3.0),        # conventional supertrend, volatility multiplier
        ("fisher_period", 25),         # fisher transform, lookback period
        ("fisher_threshold", 2.0),     # fisher transform, overbought/oversold level
        
        ("atr_period", 14),            # ATR, lookback period
        ("enable_vola_filter", False), # whether to enable volatility filter
        ("max_deviation", 20.0),       # don't trade if deviation between price and lst is larger than this value
        
        ("enable_stop", False),        # enable atr-based stoploss
        ("atr_stop_mult", 3.0),        # stoploss multiplier in ATR
        
        ("enable_limit", False),       # enable atr-based takeprofit
        ("atr_limit_mult", 3.0),       # takeprofit multiplier in ATR
        
        ("enable_rm", False),          # enable risk management
        ("rm_mode", 'breakeven'),      # 'breakeven' or 'two_stage_exit'
        ("be_trigger_mult", 1.0),      # breakeven trigger multiplier
        ("be_offset_mult", 0.5),       # breakeven offset multiplier
        ("first_target_mult", 1.0),    # first profit-taking target in ATR
        ("second_target_mult", 10.0),  # second profit-taking target in ATR
        ("first_target_pct", 0.5),     # percent of position to close when first target is hit
        
        ("sizer", "fixed_percent"),    # how to calculate position size, 'fixed_percent' or 'fixed_risk'
        ("fixed_percent", 0.95),       # percentage of account equity to calculate position size
        ("fixed_risk", 0.02),          # maximum trading loss as percentage of account equity
        ("debug", False)               # debug mode will print everything to console
    )
    
    def __init__(self):
        super().__init__()

        # replace 0 with np.nan if any
        _open = bt.If(self.data.open > 0, self.data.open, np.nan)
        high = bt.If(self.data.high > 0, self.data.high, np.nan)
        low = bt.If(self.data.low > 0, self.data.low, np.nan)
        close = bt.If(self.data.close > 0, self.data.close, np.nan)

        # ladder supertrend, trend filter
        self.lst = LadderSupertrend(_open, high, low, close, ma_type=self.p.lst_ma_type,
                                    period=self.p.lst_period, multiplier=self.p.lst_multiplier)
        self.lst_bullish = self.lst.lines.direction > 0
        self.lst_bearish = self.lst.lines.direction < 0
        self.lst_buy = bt.And(self.lst.lines.direction(-1) < 0, self.lst.lines.direction > 0)
        self.lst_sell = bt.And(self.lst.lines.direction(-1) > 0, self.lst.lines.direction < 0)
        
        # market timing, entry/exit signals
        if self.p.enable_timing:
            if self.p.signal_mode == "supertrend":
                st = SuperTrend(self.data, period=self.p.st_period, multiplier=self.p.st_multiplier)
                self.signal_buy = bt.indicators.CrossUp(close, st)
                self.signal_sell = bt.indicators.CrossDown(close, st)
            elif self.p.signal_mode == "fisher_cross_threshold":
                fisher = FisherTransform(close, period=self.p.fisher_period)
                self.signal_buy = bt.And(
                    fisher.lines.fisher(-1) > -abs(self.p.fisher_threshold),
                    fisher.lines.fisher < -abs(self.p.fisher_threshold)
                )
                self.signal_sell = bt.And(
                    fisher.lines.fisher(-1) < abs(self.p.fisher_threshold),
                    fisher.lines.fisher > abs(self.p.fisher_threshold)
                )
            elif self.p.signal_mode == "fisher_cross_signal":
                fisher = FisherTransform(close, period=self.p.fisher_period)
                fisher_signal = fisher.lines.fisher(-1)
                self.signal_buy = bt.And(
                    bt.indicators.CrossUp(fisher.lines.fisher, fisher_signal),
                    fisher.lines.fisher < -abs(self.p.fisher_threshold)
                )
                self.signal_sell = bt.And(
                    bt.indicators.CrossDown(fisher.lines.fisher, fisher_signal),
                    fisher.lines.fisher > abs(self.p.fisher_threshold)
                )
            else:
                raise ValueError(f"invalid signal mode '{self.p.signal_mode}'")
        
        # ATR
        self.atr = bt.talib.ATR(high, low, close, timeperiod=self.p.atr_period, plot=False)
        
        # keep track of breakeven order status
        self.breakeven_price = 0
        self.adjust_stop = False
        
        # two-stage exit
        self.first_target_price = None
        self.second_target_price = None
        self.first_target_order = None
        self.second_target_order = None
        
    def debug(self, msg):
        if self.p.debug:
            self.log(msg)
            
    def notify_order(self, order):
        if self.p.debug:
            super().notify_order(order)
    
    def notify_trade(self, trade):
        if self.p.debug:
            super().notify_trade(trade)
    
    def next(self):
        close = self.data.close[0]
        lst = self.lst.lines.supertrend[0]
        lst_bullish = self.lst_bullish[0]
        lst_bearish = self.lst_bearish[0]
        lst_buy = self.lst_buy[0]
        lst_sell = self.lst_sell[0]
        atr = self.atr[0]
        signal_buy = self.signal_buy[0] if self.p.enable_timing else 0.0
        signal_sell = self.signal_sell[0] if self.p.enable_timing else 0.0

        if close == 0 or np.isnan([
            lst, lst_bullish, lst_bearish, lst_buy, lst_sell,
            signal_buy, signal_sell, atr
        ]).any():
            return
        
        dev_atr = (close-lst)/atr
        
        self.debug(f"close:{close} lst:{lst:.2f} lst_bullish:{lst_bullish} lst_bearish:{lst_bearish} " \
                   f"lst_buy:{lst_buy} lst_sell:{lst_sell} signal_buy:{signal_buy} signal_sell:{signal_sell} " \
                   f"dev:{dev_atr:.2f}")
        
        long_entry = lst_buy
        long_exit = lst_sell
        short_entry = lst_sell
        short_exit = lst_buy
        
        if self.p.enable_timing:
            long_entry = lst_bullish and signal_buy
            short_entry = lst_bearish and signal_sell
            
        if self.p.enable_vola_filter:
            long_entry = long_entry and dev_atr <= abs(self.p.max_deviation)
            short_entry = short_entry and dev_atr >= -abs(self.p.max_deviation)

        pos = self.position.size

        if pos > 0 and long_exit:
            self.debug(f"Exit long, pos:{pos:.4f}")
            self.exit_long(self.data)
            if short_entry:
                self.debug("Enter short")
                self.create_short_position()
        
        if pos < 0 and short_exit:
            self.debug(f"Exit short, pos:{pos:.4f}")
            self.exit_short(self.data)
            if long_entry:
                self.debug("Enter long")
                self.create_long_position()

        if pos == 0 and long_entry:
            self.debug(f"Enter long, pos:{pos:.4f}")
            self.create_long_position()
            
        if pos == 0 and short_entry:
            self.debug(f"Enter short, pos:{pos:.4f}")
            self.create_short_position()
            
        if pos > 0 and not long_exit:
            if self.p.enable_rm:
                if self.p.rm_mode == "breakeven":
                    self.handle_long_breakeven()
                elif self.p.rm_mode == "two_stage_exit":
                    self.handle_long_two_stage_exit(pos)
                    
        if pos < 0 and not short_exit:
            if self.p.enable_rm:
                if self.p.rm_mode == "breakeven":
                    self.handle_short_breakeven()
                elif self.p.rm_mode == "two_stage_exit":
                    self.handle_short_two_stage_exit(pos)
    
    def calculate_stoploss(self, direction):
        stop_price = None
        if self.p.enable_stop:
            if direction == "long":
                stop_price = self.data.close[0] - self.atr[0]*self.p.atr_stop_mult
            elif direction == "short":
                stop_price = self.data.close[0] + self.atr[0]*self.p.atr_stop_mult
            self.debug(f"Enable stoploss, stop:{stop_price:.4f}")
        return stop_price
    
    def calculate_takeprofit(self, direction):
        limit_price = None
        if self.p.enable_limit:
            if direction == "long":
                limit_price = self.data.close[0] + self.atr[0]*self.p.atr_limit_mult
            elif direction == "short":
                limit_price = self.data.close[0] - self.atr[0]*self.p.atr_limit_mult
            self.debug(f"Enable takeprofit, limit:{limit_price:.4f}")
        return limit_price
    
    def calculate_order_amount(self, stop_price=None):
        close = self.data.close[0]
        if self.p.sizer == "fixed_percent":
            size = self.calculate_fixed_percent_order_size(close, self.p.fixed_percent)
        else:
            size = self.calculate_fixed_risk_order_size(close, stop_price, self.p.fixed_risk)
        size = self.adjust_order_size(close, size)
        self.debug(f"Order amount:{size:.4f}")
        return size
    
    def update_breakeven_prices(self, direction):
        if self.p.enable_rm and self.p.rm_mode == "breakeven":
            if direction == "long":
                self.breakeven_price = self.data.close[0] + self.atr[0]*self.p.be_trigger_mult
            elif direction == "short":
                self.breakeven_price = self.data.close[0] - self.atr[0]*self.p.be_trigger_mult
            self.adjust_stop = False
            self.debug(f"Enable breakeven, trigger:{self.breakeven_price:.4f}")
            
    def update_two_stage_exit_prices(self, direction):
        close = self.data.close[0]
        atr = self.atr[0]
        if self.p.enable_rm and self.p.rm_mode == "two_stage_exit":
            if direction == "long":
                self.first_target_price = close + atr*self.p.first_target_mult
                self.second_target_price = close + atr*self.p.second_target_mult
            elif direction == "short":
                self.first_target_price = close - atr*self.p.first_target_mult
                self.second_target_price = close - atr*self.p.second_target_mult
            self.first_target_order = None
            self.second_target_order = None
            self.debug(f"Enable two-stage exit, firstTarget:{self.first_target_price:.4f} " \
                       f"secondTarget:{self.second_target_price:.4f}")
    
    def create_long_position(self):
        stop_price = self.calculate_stoploss("long")
        limit_price = self.calculate_takeprofit("long")
        size = self.calculate_order_amount(stop_price)
        self.update_breakeven_prices("long")
        self.update_two_stage_exit_prices("long")
        self.enter_long(self.data, size, stop_price, limit_price)
        
    def create_short_position(self):
        stop_price = self.calculate_stoploss("short")
        limit_price = self.calculate_takeprofit("short")
        size = self.calculate_order_amount(stop_price)
        self.update_breakeven_prices("short")
        self.update_two_stage_exit_prices("short")
        self.enter_short(self.data, size, stop_price, limit_price)
        
    def handle_long_breakeven(self):
        close = self.data.close[0]
        atr = self.atr[0]
        
        # did price hit breakeven threshold
        if close >= self.breakeven_price and not self.adjust_stop:

            # determine new stoploss price
            stop_price = self.orders[self.data].long.entry.executed.price + atr*self.p.be_offset_mult

            # cancel old stoploss order
            self.cancel(self.orders[self.data].long.stop)

            # send new stoploss order
            stop_order = self.sell(
                price=stop_price,
                size=self.orders[self.data].long.entry.size,
                exectype=bt.Order.Stop
            )
            stop_order.addinfo(msg="Long stoploss", ticker=self.data._name)
            self.orders[self.data].long.stop = stop_order

            # adjust stop order only once
            self.adjust_stop = True
            self.debug(f"Trigger breakeven, move stoploss to {stop_price}")
            
    def handle_short_breakeven(self):
        close = self.data.close[0]
        atr = self.atr[0]
        
        # did price hit breakeven threshold
        if close <= self.breakeven_price and not self.adjust_stop:

            # determine new stoploss price
            stop_price = self.orders[self.data].short.entry.executed.price - atr*self.p.be_offset_mult

            # cancel old stoploss order
            self.cancel(self.orders[self.data].short.stop)

            # send new stoploss order
            stop_order = self.buy(
                price=stop_price,
                size=self.orders[self.data].short.entry.size,
                exectype=bt.Order.Stop
            )
            stop_order.addinfo(msg="Short stoploss", ticker=self.data._name)
            self.orders[self.data].short.stop = stop_order

            # adjust stop order only once
            self.adjust_stop = True
            self.debug(f"Trigger breakeven, move stoploss to {stop_price}")
            
    def handle_long_two_stage_exit(self, pos):
        close = self.data.close[0]
        
        # price reach first target
        if (close >= self.first_target_price and close < self.second_target_price
            and self.first_target_order is None):
            self.debug(f"Trigger first target, close:{close} firstTarget:{self.first_target_price:.4f}")
            exit_amount = pos * self.p.first_target_pct
            self.debug(f"Exit pct:{self.p.first_target_pct:.1%} pos:{pos:.4f} exit:{exit_amount:.4f}")
            self.first_target_order = self.close(self.data, exit_amount)
            self.first_target_order.addinfo(msg="FirstTargetExit", ticker=self.data._name)
            
            # move stoploss to entry price
            self.cancel(self.orders[self.data].long.stop)
            entry_price = self.orders[self.data].long.entry.executed.price
            remain_amount = pos - exit_amount
            order = self.sell(price=entry_price, size=remain_amount, exectype=bt.Order.Stop)
            order.addinfo(msg="Long breakeven stoploss", ticker=self.data._name)
            self.orders[self.data].long.stop = order

        # price reach second target
        if close >= self.second_target_price and self.second_target_order is None:
            self.debug(f"Trigger second target, close:{close} secondTarget:{self.second_target_price:.4f}")
            self.second_target_order = self.close(self.data)
            self.second_target_order.addinfo(msg="SecondTargetExit", ticker=self.data._name)
            
            # cancel conditional orders
            self.cancel(self.orders[self.data].long.stop)
            self.cancel(self.orders[self.data].long.limit)
            
    def handle_short_two_stage_exit(self, pos):
        close = self.data.close[0]
        
        # price reach first target
        if (close <= self.first_target_price and close > self.second_target_price
            and self.first_target_order is None):
            self.debug(f"Trigger first target, close:{close} firstTarget:{self.first_target_price:.4f}")
            exit_amount = pos * self.p.first_target_pct
            self.debug(f"Exit pct:{self.p.first_target_pct:.1%} pos:{pos:.4f} exit:{exit_amount:.4f}")
            self.first_target_order = self.close(self.data, abs(exit_amount))
            self.first_target_order.addinfo(msg="FirstTargetExit", ticker=self.data._name)
            
            # move stoploss to entry price
            self.cancel(self.orders[self.data].short.stop)
            entry_price = self.orders[self.data].short.entry.executed.price
            remain_amount = pos - exit_amount
            order = self.buy(price=entry_price, size=abs(remain_amount), exectype=bt.Order.Stop)
            order.addinfo(msg="Short breakeven stoploss", ticker=self.data._name)
            self.orders[self.data].short.stop = order

        # price reach second target
        if close < self.second_target_price and self.second_target_order is None:
            self.debug(f"Trigger second target, close:{close} secondTarget:{self.second_target_price:.4f}")
            self.second_target_order = self.close(self.data)
            self.second_target_order.addinfo(msg="SecondTargetExit", ticker=self.data._name)
            
            # cancel conditional orders
            self.cancel(self.orders[self.data].short.stop)
            self.cancel(self.orders[self.data].short.limit)