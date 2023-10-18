import math
from enum import Enum

import backtrader as bt
import numpy as np
from extensions.indicators import FisherTransform, IntradayHourFilter, TrendFilter


def get_deviation_from_base_price(
    n: int, base_deviation: float, growth_factor: float = 2.0
) -> float:
    """Get the deviation of the nth safety order from the base order price

    Args:
        n (int): positive int, the nth safety order
        base_deviation (float): price deviation of first safety order, 0.01 means 1%
        growth_factor (float): base of exponential function, deviation grows exponentially
            according to the number of safety orders

    Returns:
        float, percent deviation, 0.01 means 1%
    """
    out = 0.0
    if n > 0:
        for i in range(1, n + 1):
            out += base_deviation * math.pow(growth_factor, i - 1)
    return out


def get_safety_order_price(
    n: int, base_deviation: float, growth_factor: float, base_price: float
) -> float:
    """Get entry price of the nth safety order

    Args:
        n (int): positive int, the nth safety order
        base_deviation (float): price deviation of first safety order, 0.01 means 1%
        growth_factor (float): base of exponential function, deviation grows exponentially
            according to the number of safety orders
        base_price (float): entry price of base order

    Returns:
        float, entry price of the nth safety order
    """
    deviation = get_deviation_from_base_price(n, base_deviation, growth_factor)
    return base_price * (1 - deviation)


def get_safety_order_value(
    n: int, base_value: float, growth_factor: float = 2.0
) -> float:
    """Get safety order's notional value(usd)

    Args:
        n (int): positive int, the nth safety order
        base_value (float): dollar amount of first safety order
        growth_factor (float): base of exponential function, deviation grows exponentially
            according to the number of safety orders

    Returns:
        float, notional value of the nth safety order
    """
    return base_value * math.pow(growth_factor, n - 1)


class OrderType(Enum):
    BASE_ORDER = "base_order"
    SAFETY_ORDER = "safety_order"
    TAKE_PROFIT_ORDER = "take_profit_order"
    STOP_LOSS_ORDER = "stop_loss_order"
    ACTIVE_LIQUIDATION = "active_liquidation"


class QFLMeanReversion(bt.Strategy):
    params = (
        # ------------------- Trade mode ------------------- #
        ("trade_mode", "long_and_short"),  # long_only, short_only, long_and_short
        # -------------------- Trend filters -------------------- #
        ("activate_single_ma_filter", False),
        ("single_ma_type", "ema"),
        ("single_ma_period", 200),
        ("activate_double_ma_filter", False),
        ("double_ma_type", "ema"),
        ("double_ma_fast_period", 50),
        ("double_ma_slow_period", 200),
        ("activate_lst_filter", False),
        ("lst_ma_type", "mean"),
        ("lst_period", 20),
        ("lst_multiplier", 3.0),
        ("activate_supertrend_filter", False),
        ("supertrend_period", 10),
        ("supertrend_multiplier", 3.0),
        ("activate_alphatrend_filter", False),
        ("alphatrend_period", 14),
        ("alphatrend_multiplier", 3.0),
        ("activate_detrend_price_filter", False),
        ("detrend_price_period", 100),
        ("detrend_price_smooth_period", 100),
        ("detrend_price_fisher_period", 10),
        # -------------------- Time filters -------------------- #
        ("activate_time_filter", False),
        ("start_hour", 0),
        ("hours", 8),
        # -------------------- Basic signals -------------------- #
        ("fisher_period", 10),  # fisher transform, lookback period
        ("fisher_threshold", 2.0),  # fisher transform, overbought/oversold threshold
        ("atr_period", 14),  # atr, lookback period
        ("order_value", 100),  # dollar amount for base order and safety order
        ("order_deviation", 1.0),  # order price interval in atr
        ("max_safety_orders", 3),  # max number of safety orders
        ("take_profit_atr_mult", 1.0),
        # -------------------- Risk management -------------------- #
        ("enable_stop_loss", False),
        ("stop_loss_type", "percent"),  # percent or atr
        ("stop_loss_distance", 3.0),  # 3.0 means 3% or 3*ATR depends on stop type
        # -------------------- Other params -------------------- #
        ("price_precision", 1),
        ("amount_precision", 3),
        ("debug", False),
    )

    def __init__(self):
        # clean data
        _open = bt.If(self.data.open > 0, self.data.open, np.nan)
        high = bt.If(self.data.high > 0, self.data.high, np.nan)
        low = bt.If(self.data.low > 0, self.data.low, np.nan)
        close = bt.If(self.data.close > 0, self.data.close, np.nan)

        # indicators
        self.fisher = FisherTransform(close, period=self.p.fisher_period)
        self.fisher_signal = self.fisher.lines.fisher(-1)
        self.fisher_buy = bt.And(
            self.fisher.lines.fisher < -abs(self.p.fisher_threshold),
            bt.indicators.CrossUp(
                self.fisher.lines.fisher, self.fisher_signal, plot=False
            ),
        )
        self.fisher_sell = bt.And(
            self.fisher.lines.fisher > abs(self.p.fisher_threshold),
            bt.indicators.CrossDown(
                self.fisher.lines.fisher, self.fisher_signal, plot=False
            ),
        )
        self.atr = bt.talib.ATR(
            high, low, close, timeperiod=self.p.atr_period, plot=False
        )

        # trend filter
        self.trend_filter = TrendFilter(
            _open,
            high,
            low,
            close,
            activate_single_ma=self.p.activate_single_ma_filter,
            single_ma_type=self.p.single_ma_type,
            single_ma_period=self.p.single_ma_period,
            activate_double_ma=self.p.activate_double_ma_filter,
            double_ma_type=self.p.double_ma_type,
            double_ma_fast_period=self.p.double_ma_fast_period,
            double_ma_slow_period=self.p.double_ma_slow_period,
            activate_lst=self.p.activate_lst_filter,
            lst_ma_type=self.p.lst_ma_type,
            lst_period=self.p.lst_period,
            lst_multiplier=self.p.lst_multiplier,
            activate_supertrend=self.p.activate_supertrend_filter,
            supertrend_period=self.p.supertrend_period,
            supertrend_multiplier=self.p.supertrend_multiplier,
            activate_alphatrend=self.p.activate_alphatrend_filter,
            alphatrend_period=self.p.alphatrend_period,
            alphatrend_multiplier=self.p.alphatrend_multiplier,
            activate_detrend_price=self.p.activate_detrend_price_filter,
            detrend_price_period=self.p.detrend_price_period,
            detrend_price_smooth_period=self.p.detrend_price_smooth_period,
            detrend_price_fisher_period=self.p.detrend_price_fisher_period,
            plot=False,
        )

        # time filter
        self.time_filter = IntradayHourFilter(
            self.data, start_hour=self.p.start_hour, hours=self.p.hours, plot=False
        )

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
                        self.update_long_stop_loss_price()
                    else:
                        self.update_short_stop_loss_price()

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
        fisher = self.fisher.lines.fisher[0]
        fisher_signal = self.fisher_signal[0]
        fisher_buy = self.fisher_buy[0]
        fisher_sell = self.fisher_sell[0]
        atr = self.atr[0]
        trend_filter = self.trend_filter[0]
        prev_trend_filter = self.trend_filter[-1]
        time_filter = self.time_filter[0]

        has_na = np.isnan(
            [fisher_buy, fisher_sell, atr, prev_trend_filter, time_filter]
        ).any()
        if close == 0 or has_na:
            return

        self.debug(
            f"close:{close} fisher:{fisher:.2f} fisher_signal:{fisher_signal:.2f} "
            f"fisher_buy:{fisher_buy} fisher_sell:{fisher_sell} trend_filter:{trend_filter} "
            f"time_filter:{time_filter}"
        )

        # Generate trade signals
        long_entry = fisher_buy
        long_exit = fisher_sell
        short_entry = fisher_sell
        short_exit = fisher_buy

        # Adjust signals with trend filter
        if (
            self.p.activate_single_ma_filter
            or self.p.activate_double_ma_filter
            or self.p.activate_lst_filter
            or self.p.activate_supertrend_filter
            or self.p.activate_alphatrend_filter
            or self.p.activate_detrend_price_filter
        ):
            long_entry = long_entry and trend_filter > 0
            long_exit = long_exit or (trend_filter < 0 and prev_trend_filter >= 0)
            short_entry = short_entry and trend_filter < 0
            short_exit = short_exit or (trend_filter > 0 and prev_trend_filter <= 0)

        # Adjust signals with time filter(only affect entry signals)
        if self.p.activate_time_filter:
            long_entry = long_entry and time_filter > 0
            short_entry = short_entry and time_filter > 0

        # Adjust signals with trade mode
        if self.p.trade_mode == "long_only":
            short_entry = short_exit = False
        elif self.p.trade_mode == "short_only":
            long_entry = long_exit = False

        pos = self.position.size

        # Manage long position
        if pos == 0 and long_entry:
            self.debug("Enter long position")
            self.enter_long(close)

        if pos > 0:
            exit, msg, order_type = self.check_long_exit(long_exit, close)
            if exit:
                self.close_position("long", msg, order_type)
                if short_entry:  # long2short
                    self.debug("Enter short position")
                    self.enter_short(close)

        # Manage short position
        if pos == 0 and short_entry:
            self.debug("Enter short position")
            self.enter_short(close)

        if pos < 0:
            exit, msg, order_type = self.check_short_exit(short_exit, close)
            if exit:
                self.close_position("short", msg, order_type)
                if long_entry:  # short2long
                    self.debug("Enter long position")
                    self.enter_long(close)

    def create_base_order(self, base_order_price, side):
        base_order_amount = round(
            self.p.order_value / base_order_price, self.p.amount_precision
        )
        self.debug(
            f"Create base order, price:{base_order_price} amount:{base_order_amount} "
            f"value:{base_order_price*base_order_amount:.2f}"
        )
        if side == "long":
            order = self.buy(
                data=self.data, size=base_order_amount, exectype=bt.Order.Market
            )
        else:  # short
            order = self.sell(
                data=self.data, size=base_order_amount, exectype=bt.Order.Market
            )
        order.addinfo(
            msg="Base order", ticker=self.data._name, order_type=OrderType.BASE_ORDER
        )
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
            self.debug(
                f"Create safety order({i}) price:{price} amount:{amount} value:{price*amount:.2f}"
            )
            if side == "long":
                order = self.buy(
                    data=self.data, size=amount, price=price, exectype=bt.Order.Limit
                )
            else:
                order = self.sell(
                    data=self.data, size=amount, price=price, exectype=bt.Order.Limit
                )
            order.addinfo(
                msg=f"Safety order({i})",
                ticker=self.data._name,
                order_type=OrderType.SAFETY_ORDER,
            )
            self.safety_orders.append(order)

    def enter_long(self, close):
        self.create_base_order(close, "long")
        self.create_safety_orders(close, "long")

    def enter_short(self, close):
        self.create_base_order(close, "short")
        self.create_safety_orders(close, "short")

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

    def update_long_stop_loss_price(self):
        if self.p.stop_loss_type == "percent":
            self.stop_loss_price = self.base_order.executed.price * (
                1 - self.p.stop_loss_distance / 100
            )
        elif self.p.stop_loss_type == "atr":
            self.stop_loss_price = (
                self.base_order.executed.price - self.p.stop_loss_distance * self.atr[0]
            )

    def update_short_stop_loss_price(self):
        if self.p.stop_loss_type == "percent":
            self.stop_loss_price = self.base_order.executed.price * (
                1 + self.p.stop_loss_distance / 100
            )
        elif self.p.stop_loss_type == "atr":
            self.stop_loss_price = (
                self.base_order.executed.price + self.p.stop_loss_distance * self.atr[0]
            )
