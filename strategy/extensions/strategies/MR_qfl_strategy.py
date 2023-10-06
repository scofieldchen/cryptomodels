import math
from enum import Enum

import backtrader as bt
import numpy as np
import pandas as pd

from extensions.indicators import FisherTransform, LadderSupertrend


def get_deviation_from_base_price(n: int, base_deviation: float, growth_factor: float = 2.0) -> float:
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


def get_safety_order_price(n: int, base_deviation: float, growth_factor: float, base_price: float) -> float:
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


def get_safety_order_value(n: int, base_value: float, growth_factor: float = 2.0) -> float:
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


# class TradeAnalyzer(bt.Analyzer):
#     """Custom analyzer to analyze trades of QFL mean reversion strategy"""

#     def __init__(self):
#         self.output = []

#         # keep track of worst price since trade starts
#         self.worst_price = None
#         self.worst_price_time = None

#         # get leverage to calculate required margin
#         self.leverage = self.strategy.broker.getcommissioninfo(self.data).get_leverage()

#     def notify_trade(self, trade):
#         if not trade.isclosed:
#             return

#         safety_orders = self.get_safety_orders(trade)
#         entry_orders = self.get_entry_orders(trade)
#         total_value = sum(
#             [order.executed.price * order.executed.size for order in entry_orders]
#         )
#         total_amount = sum([order.executed.size for order in entry_orders])
#         try:
#             avg_entry_price = total_value / total_amount
#         except ZeroDivisionError:
#             avg_entry_price = 0.0

#         self.output.append(
#             {
#                 "ticker": self.data._name,
#                 "side": "long" if trade.history[0].event.size > 0 else "short",
#                 "entry_price": trade.history[0].event.price,
#                 "exit_price": trade.history[-1].event.price,
#                 "safety_orders": len(safety_orders),
#                 "total_value": abs(total_value),
#                 "total_amount": abs(total_amount),
#                 "required_capital": abs(total_value / self.leverage),
#                 "avg_entry_price": avg_entry_price,
#                 "trade_pnl": trade.pnl,
#                 "commission": trade.commission,
#                 "net_pnl": trade.pnlcomm,
#                 "worst_price": self.worst_price,
#                 "worst_price_time": self.worst_price_time,
#                 "entry_time": bt.num2date(trade.dtopen),
#                 "exit_time": bt.num2date(trade.dtclose),
#             }
#         )

#     def next(self):
#         pos = self.strategy.position.size

#         if pos > 0:
#             if self.worst_price is None:
#                 self.worst_price = self.data.low[0]
#                 self.worst_price_time = self.data.datetime.datetime(0)
#             else:
#                 if self.data.low[0] < self.worst_price:
#                     self.worst_price = self.data.low[0]
#                     self.worst_price_time = self.data.datetime.datetime(0)
#         elif pos < 0:
#             if self.worst_price is None:
#                 self.worst_price = self.data.high[0]
#                 self.worst_price_time = self.data.datetime.datetime(0)
#             else:
#                 if self.data.high[0] > self.worst_price:
#                     self.worst_price = self.data.high[0]
#                     self.worst_price_time = self.data.datetime.datetime(0)
#         else:
#             self.worst_price = None

#     def get_safety_orders(self, trade):
#         return [
#             x.event.order
#             for x in trade.history
#             if x.event.order.info.order_type is OrderType.SAFETY_ORDER
#         ]

#     def get_entry_orders(self, trade):
#         return [
#             x.event.order
#             for x in trade.history
#             if x.event.order.info.order_type
#             in [OrderType.BASE_ORDER, OrderType.SAFETY_ORDER]
#         ]

#     def get_analysis(self):
#         trades = pd.DataFrame.from_records(self.output)

#         total = len(trades)
#         is_winning = trades["net_pnl"] > 0
#         winning = sum(is_winning)
#         losing = total - winning
#         winning_ratio = winning / total

#         total_profit = trades["net_pnl"][is_winning].sum()
#         total_loss = trades["net_pnl"][~is_winning].sum()
#         profit_factor = abs(total_profit / total_loss)

#         duration = trades["exit_time"] - trades["entry_time"]
#         duration_in_hours = duration.dt.total_seconds() / 3600
#         duration_in_days = duration_in_hours / 24

#         deviation = trades["worst_price"] / trades["entry_price"] - 1

#         return {
#             "trades": trades,
#             "total_trades": total,
#             "winning_trades": winning,
#             "losing_trades": losing,
#             "winning_ratio": winning_ratio,
#             "profit_factor": profit_factor,
#             "max_duration_in_hours": np.max(duration_in_hours),
#             "avg_duration_in_hours": np.mean(duration_in_hours),
#             "max_duration_in_days": np.max(duration_in_days),
#             "avg_duration_in_days": np.mean(duration_in_days),
#             "max_position_value": np.max(trades["total_value"]),
#             "avg_position_value": np.mean(trades["total_value"]),
#             "max_position_amount": np.max(trades["total_amount"]),
#             "avg_position_amount": np.mean(trades["total_amount"]),
#             "max_required_capital": np.max(trades["required_capital"]),
#             "avg_required_capital": np.mean(trades["required_capital"]),
#             "total_pnl": np.sum(trades["trade_pnl"]),
#             "total_comm": np.sum(trades["commission"]),
#             "net_pnl": np.sum(trades["net_pnl"]),
#             "max_deviation": np.max(np.abs(deviation)),
#             "avg_deviation": np.mean(np.abs(deviation)),
#             "max_so_used": np.max(trades["safety_orders"]),
#             "avg_so_used": np.mean(trades["safety_orders"]),
#         }


class QFLMeanReversion(bt.Strategy):
    params = (
        # ------------------------ direction ------------------------ #
        ("trade_mode", "long"),  # "long", "short", "both"

        # ------------------------ indicators ------------------------ #
        ("lst_ma_type", "mean"),       # ladder supertrend, ma type, 'mean','median','high'
        ("lst_period", 10),            # ladder supertrend, lookback period
        ("lst_multiplier", 3.0),       # ladder supertrend, volatility multiplier
        ("fisher_period", 10),         # fisher transform, lookback period
        ("fisher_threshold", 2.0),     # fisher transform, overbought/oversold threshold
        ("atr_period", 14),            # atr, lookback period
        
        # ------------------------ orders ------------------------ #
        ("order_value", 100),          # dollar amount for base order and safety order
        ("order_deviation", 1.0),      # order price interval in atr
        ("max_safety_orders", 3),      # max number of safety orders
        ("take_profit_atr_mult", 1.0), # volatility multiplier to calculate take profit price
        ("enable_stop_loss", False),   # whether to enable stop loss
        ("stop_loss_atr_mult", 10.0),  # volatility multiplier to calculate stop loss price
        
        # ------------------------ utils ------------------------ #
        ("price_precision", 1),    # the order price is accurate to the number of decimal places
        ("amount_precision", 3),   # the order quantity is accurate to the number of decimal places
        ("debug", False)           # print logs to console or not
    )

    def __init__(self):
        # clean data
        _open = bt.If(self.data.open > 0, self.data.open, np.nan)
        high = bt.If(self.data.high > 0, self.data.high, np.nan)
        low = bt.If(self.data.low > 0, self.data.low, np.nan)
        close = bt.If(self.data.close > 0, self.data.close, np.nan)

        # indicators
        self.lst = LadderSupertrend(
            _open,
            high,
            low,
            close,
            ma_type=self.p.lst_ma_type,
            period=self.p.lst_period,
            multiplier=self.p.lst_multiplier,
        )
        self.lst_bullish = self.lst.lines.direction > 0
        self.lst_bearish = self.lst.lines.direction < 0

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
        lst_bullish = self.lst_bullish[0]
        lst_bearish = self.lst_bearish[0]
        fisher_buy = self.fisher_buy[0]
        fisher_sell = self.fisher_sell[0]
        atr = self.atr[0]

        has_na = np.isnan(
            [lst_bullish, lst_bearish, fisher_buy, fisher_sell, atr]
        ).any()
        if close == 0 or has_na:
            return

        self.debug(
            f"close:{close} lst_bullish:{lst_bullish} lst_bearish:{lst_bearish} fisher_buy:{fisher_buy} "
            f"fisher_sell:{fisher_sell} atr:{atr:.2f}"
        )

        long_entry = lst_bullish and fisher_buy
        long_exit = lst_bearish
        short_entry = lst_bearish and fisher_sell
        short_exit = lst_bullish

        pos = self.position.size

        if self.p.trade_mode == "long":
            self.trade_long(pos, close, long_entry, long_exit)
        elif self.p.trade_mode == "short":
            self.trade_short(pos, close, short_entry, short_exit)
        else:
            self.trade_long(pos, close, long_entry, long_exit)
            self.trade_short(pos, close, short_entry, short_exit)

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
