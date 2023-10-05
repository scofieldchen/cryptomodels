import math

import backtrader as bt
import numpy as np
import pandas as pd
from extensions.indicators.alma import ALMA
from extensions.indicators.fisher import FisherTransform
from MR_qfl_strategy import (OrderType, get_deviation_from_base_price,
                             get_safety_order_price, get_safety_order_value)


class DetrendPriceReversion(bt.Strategy):
    params = (
        ("period", 100),              # Period for calculate detrended price
        ("smooth_period", 50),        # Period for calculate ALMA
        ("fisher_period", 20),        # Period for calculate Fisher Transform
        ("atr_period", 14),           # Period for calculate ATR

        ("order_value", 100),          # dollar amount for base order and safety order
        ("order_deviation", 1.0),      # order price interval in atr
        ("max_safety_orders", 3),      # max number of safety orders
        ("take_profit_atr_mult", 1.0), # volatility multiplier to calculate take profit price
        ("enable_stop_loss", False),   # whether to enable stop loss
        ("stop_loss_atr_mult", 10.0),  # volatility multiplier to calculate stop loss price
    
        ("price_precision", 1),    # number of decimal places for order price
        ("amount_precision", 3),   # number of decimal places for order amount
        ("debug", False)           # whether to print debug messages
    )

    def __init__(self):
        # Clean input data
        high = bt.If(self.data.high > 0, self.data.high, np.nan)
        low = bt.If(self.data.low > 0, self.data.low, np.nan)
        close = bt.If(self.data.close > 0, self.data.close, np.nan)

        # Indicators
        adjusted_period = math.floor(self.p.period / 2) + 1
        ma = bt.talib.EMA(close, timeperiod=adjusted_period, plot=False)
        detrended_price = close - ma(-adjusted_period)
        self.smooth_detrended_price = ALMA(detrended_price, window=self.p.smooth_period, offset=0.85, sigma=6, plot=False)
        self.fisher = FisherTransform(self.smooth_detrended_price, period=self.p.fisher_period, plot=False)
        self.fisher_lag = self.fisher.lines.fisher(-1)
        self.atr = bt.talib.ATR(high, low, close, timeperiod=self.p.atr_period, plot=False)

        # Signals
        self.fisher_cross_up = bt.indicators.CrossUp(self.fisher.lines.fisher, self.fisher_lag, plot=False)
        self.fisher_cross_down = bt.indicators.CrossDown(self.fisher.lines.fisher, self.fisher_lag, plot=False)

        # keep track of orders, clear order list when the trade has been closed
        self.base_order = None
        self.exit_order = None
        self.safety_orders = []
        self.entry_orders = []

        # keep track of stoploss and takeprofit prices
        self.stop_loss_price = 0
        self.take_profit_price = 0
    
    @property
    def avg_entry_price(self):
        total_volume = sum(
            [order.executed.price * order.executed.size for order in self.entry_orders]
        )
        total_amount = sum([order.executed.size for order in self.entry_orders])
        try:
            return total_volume / total_amount
        except ZeroDivisionError:
            return 0.0

    @property
    def total_position_size(self):
        return sum([order.executed.size for order in self.entry_orders])

    def debug(self, msg):
        if self.p.debug:
            _dt = self.data.datetime.datetime(0)
            print(f"{_dt:%Y-%m-%d %H:%M:%S} - {msg}")

    def notify_order(self, order):
        if order.status in [order.Created, order.Submitted, order.Accepted]:
            return

        side = "Buy" if order.isbuy() else "Sell"

        if order.status in [order.Completed]:
            if self.p.debug:
                msg_header = "-" * 10 + f"Order({order.getstatusname()})" + "-" * 10
                print(msg_header)
                print(f"Ticker: {order.info.ticker}")
                print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
                print(f"Side: {side}")
                print(f"Price: {order.executed.price}")
                print(f"Size: {order.executed.size}")
                print(f"Value: {order.executed.value}")
                print(f"Comm: {order.executed.comm}")
                print(f"Message: {order.info.msg}")
                print("-" * len(msg_header))

            # save executed entry orders
            if order.info.order_type in [OrderType.BASE_ORDER, OrderType.SAFETY_ORDER]:
                self.entry_orders.append(order)

                # update take profit prices
                if order.isbuy():
                    self.take_profit_price = (
                        self.avg_entry_price + self.p.take_profit_atr_mult * self.atr[0]
                    )
                else:
                    self.take_profit_price = (
                        self.avg_entry_price - self.p.take_profit_atr_mult * self.atr[0]
                    )

                # update stop loss price
                if order.info.order_type is OrderType.BASE_ORDER:
                    if order.isbuy():
                        self.stop_loss_price = (
                            self.base_order.executed.price
                            - self.p.stop_loss_atr_mult * self.atr[0]
                        )
                    else:
                        self.stop_loss_price = (
                            self.base_order.executed.price
                            + self.p.stop_loss_atr_mult * self.atr[0]
                        )

        if order.status in [order.Canceled, order.Margin, order.Rejected]:
            if self.p.debug:
                msg_header = "-" * 10 + f"Order({order.getstatusname()})" + "-" * 10
                print(msg_header)
                print(f"Ticker: {order.info.ticker}")
                print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
                print(f"Side: {side}")
                print(f"Price: {order.created.price}")
                print(f"Size: {order.created.size}")
                print(f"Message: {order.info.msg}")
                print("-" * len(msg_header))

    def notify_trade(self, trade):
        if self.p.debug and trade.isclosed:
            side = "long" if trade.history[0].event.size > 0 else "short"
            entry_price = trade.history[len(trade.history) - 1].status.price
            exit_price = trade.history[len(trade.history) - 1].event.price

            msg_header = "-" * 10 + "Notify trade" + "-" * 10
            print(msg_header)
            print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
            print(f"Ticker: {trade.data._name}")
            print(f"Side: {side}")
            print(f"Entry: {entry_price}")
            print(f"Exit: {exit_price}")
            print(f"Trade pnl:{trade.pnl:.2f}")
            print(f"Net pnl:{trade.pnlcomm:.2f}")
            print("-" * len(msg_header))

    def notify_cashvalue(self, cash, value):
        if self.p.debug and cash <= value * 0.05:
            self.debug(f"Free cash too low, cash:{cash:.2f} value:{value:.2f}")
    
    def next(self):
        close = self.data.close[0]
        smooth_detrended_price = self.smooth_detrended_price[0]
        fisher = self.fisher.lines.fisher[0]
        fisher_lag = self.fisher_lag[0]
        fisher_cross_up = self.fisher_cross_up[0]
        fisher_cross_down = self.fisher_cross_down[0]
        atr = self.atr[0]

        # Check if data is available
        has_na = np.isnan([
            smooth_detrended_price, fisher, fisher_lag, 
            fisher_cross_up, fisher_cross_down, atr
        ]).any()
        if close == 0 or has_na:
            return
        
        self.debug(f"Close: {close:.2f} SDP: {smooth_detrended_price:.2f} Fisher: {fisher:.2f} " \
                   f"FisherLag: {fisher_lag:.2f} FisherCrossUp: {fisher_cross_up} " \
                   f"FisherCrossDown: {fisher_cross_down} ATR: {atr:.2f}")
        
        # Generate entry and exit signals
        long_entry = fisher < 0 and fisher_cross_up and smooth_detrended_price < 0
        long_exit = fisher_cross_down
        # short_entry = fisher > 0 and fisher_cross_down and smooth_detrended_price > 0
        # short_exit = False

        # Manage orders
        pos = self.position.size
        self.trade_long(pos, close, long_entry, long_exit)
        # self.trade_short(pos, close, short_entry, short_exit)

    def create_base_order(self, base_order_price, side):
        base_order_amount = round(self.p.order_value / base_order_price, self.p.amount_precision)
        self.debug(
            f"Create base order, price:{base_order_price} amount:{base_order_amount} "
            f"value:{base_order_price*base_order_amount:.2f}"
        )
        if side == "long":
            order = self.buy(data=self.data, size=base_order_amount, exectype=bt.Order.Market)
        else:  # short
            order = self.sell(data=self.data, size=base_order_amount, exectype=bt.Order.Market)
        order.addinfo(msg="Base order", ticker=self.data._name, order_type=OrderType.BASE_ORDER)
        self.base_order = order

    def create_safety_orders(self, base_order_price, side):
        for i in range(1, self.p.max_safety_orders + 1):
            if side == "long":
                price = round(
                    base_order_price - i * self.p.order_deviation * self.atr[0],
                    self.p.price_precision,
                )
            else:
                price = round(
                    base_order_price + i * self.p.order_deviation * self.atr[0],
                    self.p.price_precision,
                )
            amount = round(self.p.order_value / price, self.p.amount_precision)
            self.debug(f"Create safety order({i}) price:{price} amount:{amount} value:{price*amount:.2f}")
            if side == "long":
                order = self.buy(data=self.data, size=amount, price=price, exectype=bt.Order.Limit)
            else:
                order = self.sell(data=self.data, size=amount, price=price, exectype=bt.Order.Limit)
            order.addinfo(
                msg=f"Safety order({i})",
                ticker=self.data._name,
                order_type=OrderType.SAFETY_ORDER,
            )
            self.safety_orders.append(order)

    def check_long_exit(self, exit_signal, close):
        exit = False
        msg = ""
        order_type = None

        if exit_signal:
            exit = True
            msg = "Long exit"
            order_type = OrderType.ACTIVE_LIQUIDATION
            self.debug("Exit long position")
        elif close >= self.take_profit_price:
            exit = True
            msg = "Take profit"
            order_type = OrderType.TAKE_PROFIT_ORDER
            self.debug(
                f"Take profit hit, close:{close}, limit:{self.take_profit_price:.4f}"
            )
        elif self.p.enable_stop_loss and close <= self.stop_loss_price:
            exit = True
            msg = "Stop loss"
            order_type = OrderType.STOP_LOSS_ORDER
            self.debug(f"Stop loss hit, close:{close}, stop:{self.stop_loss_price:.4f}")

        return exit, msg, order_type

    def check_short_exit(self, exit_signal, close):
        exit = False
        msg = ""
        order_type = None

        if exit_signal:
            exit = True
            msg = "Short exit"
            order_type = OrderType.ACTIVE_LIQUIDATION
            self.debug("Exit short position")
        elif close <= self.take_profit_price:
            exit = True
            msg = "Take profit"
            order_type = OrderType.TAKE_PROFIT_ORDER
            self.debug(
                f"Take profit hit, close:{close}, limit:{self.take_profit_price:.4f}"
            )
        elif self.p.enable_stop_loss and close >= self.stop_loss_price:
            exit = True
            msg = "Stop loss"
            order_type = OrderType.STOP_LOSS_ORDER
            self.debug(f"Stop loss hit, close:{close}, stop:{self.stop_loss_price:.4f}")

        return exit, msg, order_type

    def cancel_orders(self):
        for safety_order in self.safety_orders:
            self.cancel(safety_order)
        self.safety_orders.clear()
        self.entry_orders.clear()

    def close_position(self, side, msg, order_type):
        if side == "long":
            order = self.sell(
                data=self.data, size=self.total_position_size, exectype=bt.Order.Market
            )
        else:
            order = self.buy(
                data=self.data,
                size=abs(self.total_position_size),
                exectype=bt.Order.Market,
            )
        order.addinfo(msg=msg, ticker=self.data._name, order_type=order_type)
        self.exit_order = order
        self.cancel_orders()

    def trade_long(self, pos, close, long_entry, long_exit):
        if pos == 0 and long_entry:
            self.debug(f"Open long position")
            self.create_base_order(close, "long")
            self.create_safety_orders(close, "long")

        if pos > 0:
            exit, msg, order_type = self.check_long_exit(long_exit, close)
            if exit:
                self.close_position("long", msg, order_type)

    def trade_short(self, pos, close, short_entry, short_exit):
        if pos == 0 and short_entry:
            self.debug(f"Open short position")
            self.create_base_order(close, "short")
            self.create_safety_orders(close, "short")

        if pos < 0:
            exit, msg, order_type = self.check_short_exit(short_exit, close)
            if exit:
                self.close_position("short", msg, order_type)