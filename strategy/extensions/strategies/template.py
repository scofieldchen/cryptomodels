from typing import Optional
from dataclasses import dataclass

import backtrader as bt


@dataclass
class OrderCollection:
    entry: Optional[bt.Order] = None
    exit: Optional[bt.Order] = None
    stop: Optional[bt.Order] = None
    limit: Optional[bt.Order] = None
    

@dataclass
class TradeOrders:
    long: OrderCollection = OrderCollection()
    short: OrderCollection = OrderCollection()
    
    
class TemplateStrategy(bt.Strategy):
    """
    This template strategy provides methods for manipulating orders
    """
    def __init__(self):
        # create dict to store orders for all tickers, data object as key
        self.orders = {d:TradeOrders() for d in self.datas}
        
    def log(self, msg):
        _dt = self.data.datetime.datetime(0)
        print(f"{_dt:%Y-%m-%d %H:%M:%S} - {msg}")
        
    def notify_order(self, order):
        # order needs submitted to broker first, nothing to do
        if order.status in [order.Submitted, order.Accepted]:
            return
        
        # check if an order has been completed
        if order.status in [order.Completed]:
            if order.isbuy():
                side = "Buy"
            elif order.issell():
                side = "Sell"
            
            print("-"*10, "Notify Order", "-"*10)
            print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
            print(f"Status: {order.getstatusname()}")
            print(f"Ticker: {order.info.ticker}")
            print(f"Message: {order.info.msg}")
            print(f"Side: {side}")
            print(f"Price: {order.executed.price}")
            print(f"Size: {order.executed.size}")
            print(f"Value: {order.executed.value}")
            print(f"Comm: {order.executed.comm}")
            print("-"*34)
            
        # broker may reject the order
        if order.status in [order.Canceled, order.Margin, order.Rejected]:
            print("-"*10, "Notify Order", "-"*10)
            print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
            print(f"Status: {order.getstatusname()}")
            print(f"Ticker: {order.info.ticker}")
            print(f"Message: {order.info.msg}")
            print("-"*34)
                    
    def notify_trade(self, trade):
        if not trade.isclosed:
            return
        
        direction = "short"
        if trade.history[0].event.size > 0:
            direction = "long"
        
        entry_price = trade.history[len(trade.history)-1].status.price
        exit_price = trade.history[len(trade.history)-1].event.price
        
        print("-"*10, "Notify trade", "-"*10)
        print(f"Time: {self.data.datetime.datetime(0):%Y-%m-%d %H:%M:%S}")
        print(f"Ticker: {trade.data._name}")
        print(f"Dir: {direction}")
        print(f"Entry: {entry_price}")
        print(f"Exit: {exit_price}")
        print(f"Trade pnl:{trade.pnl:.2f}")
        print(f"Net pnl:{trade.pnlcomm:.2f}")
        print("-"*34)
        
    def exit_long(self, data):
        """
        Exit long positions and cancel all conditional orders
        """
        close_order = self.close(data)
        close_order.addinfo(msg="Long exit", ticker=data._name)
        self.orders[data].long.exit = close_order
        
        if self.orders[data].long.stop is not None:
            self.cancel(self.orders[data].long.stop)
            
        if self.orders[data].long.limit is not None:
            self.cancel(self.orders[data].long.limit)
            
    def exit_short(self, data):
        """
        Exit short positions and cancel all conditional orders
        """
        close_order = self.close(data)
        close_order.addinfo(msg="Short exit", ticker=data._name)
        self.orders[data].short.exit = close_order
        
        if self.orders[data].short.stop is not None:
            self.cancel(self.orders[data].short.stop)
        
        if self.orders[data].short.limit is not None:
            self.cancel(self.orders[data].short.limit)
            
    def enter_long(self, data, size, stopprice=None, limitprice=None):
        """
        Market buy with stoploss or takeprofit
        """
        if stopprice is None and limitprice is None:
            self._enter_long(data, size)
        elif stopprice is None and limitprice is not None:
            self._enter_long_with_limit(data, size, limitprice)
        elif stopprice is not None and limitprice is None:
            self._enter_long_with_stop(data, size, stopprice)
        else:
            self._enter_long_with_stoplimit(data, size, stopprice, limitprice)
        
    def _enter_long(self, data, size):
        """
        Market buy without stoploss and takeprofit
        """
        buy_order = self.buy(data=data, size=size, exectype=bt.Order.Market)
        buy_order.addinfo(msg="Long entry", ticker=data._name)
        self.orders[data].long.entry = buy_order
        
    def _enter_long_with_stop(self, data, size, stopprice):
        """
        Market buy with stoploss order
        """
        buy_order = self.buy(data=data, size=size, exectype=bt.Order.Market, transmit=False)
        sell_order = self.sell(
            data=data,
            price=stopprice,
            size=buy_order.size,
            exectype=bt.Order.Stop,
            transmit=True,
            parent=buy_order
        )
        buy_order.addinfo(msg="Long entry", ticker=data._name)
        sell_order.addinfo(msg="Long stoploss", ticker=data._name)
        self.orders[data].long.entry = buy_order
        self.orders[data].long.stop = sell_order
        
    def _enter_long_with_limit(self, data, size, limitprice):
        """
        Market buy with takeprofit order
        """
        buy_order = self.buy(data=data, size=size, exectype=bt.Order.Market, transmit=False)
        sell_order = self.sell(
            data=data,
            price=limitprice,
            size=buy_order.size,
            exectype=bt.Order.Limit,
            transmit=True,
            parent=buy_order
        )
        buy_order.addinfo(msg="Long entry", ticker=data._name)
        sell_order.addinfo(msg="Long takeprofit", ticker=data._name)
        self.orders[data].long.entry = buy_order
        self.orders[data].long.limit = sell_order
    
    def _enter_long_with_stoplimit(self, data, size, stopprice, limitprice):
        """
        Market buy with stoploss and takeprofit
        """
        buy_order, stop_order, limit_order = self.buy_bracket(
            data=data,
            size=size,
            exectype=bt.Order.Market,
            stopprice=stopprice,
            stopexec=bt.Order.Stop,
            limitprice=limitprice,
            limitexec=bt.Order.Limit
        )
        buy_order.addinfo(msg="Long entry", ticker=data._name)
        stop_order.addinfo(msg="Long stoploss", ticker=data._name)
        limit_order.addinfo(msg="Long takeprofit", ticker=data._name)
        self.orders[data].long.entry = buy_order
        self.orders[data].long.stop = stop_order
        self.orders[data].long.limit = limit_order
        
    def enter_short(self, data, size, stopprice=None, limitprice=None):
        """
        Market sell with stoploss or takeprofit
        """
        if stopprice is None and limitprice is None:
            self._enter_short(data, size)
        elif stopprice is None and limitprice is not None:
            self._enter_short_with_limit(data, size, limitprice)
        elif stopprice is not None and limitprice is None:
            self._enter_short_with_stop(data, size, stopprice)
        else:
            self._enter_short_with_stoplimit(data, size, stopprice, limitprice)
        
    def _enter_short(self, data, size):
        """
        Market sell without stoploss and takeprofit
        """
        sell_order = self.sell(data=data, size=size, exectype=bt.Order.Market)
        sell_order.addinfo(msg="Short entry", ticker=data._name)
        self.orders[data].short.entry = sell_order
        
    def _enter_short_with_stop(self, data, size, stopprice):
        """
        Market sell with stoploss order
        """
        sell_order = self.sell(data=data, size=size, exectype=bt.Order.Market, transmit=False)
        buy_order = self.buy(
            data=data,
            price=stopprice,
            size=sell_order.size,
            exectype=bt.Order.Stop,
            transmit=True,
            parent=sell_order
        )
        sell_order.addinfo(msg="Short entry", ticker=data._name)
        buy_order.addinfo(msg="Short stoploss", ticker=data._name)
        self.orders[data].short.entry = sell_order
        self.orders[data].short.stop = buy_order
        
    def _enter_short_with_limit(self, data, size, limitprice):
        """
        Market sell with takeprofit order
        """
        sell_order = self.sell(data=data, size=size, exectype=bt.Order.Market, transmit=False)
        buy_order = self.buy(
            data=data,
            price=limitprice,
            size=sell_order.size,
            exectype=bt.Order.Limit,
            transmit=True,
            parent=sell_order
        )
        sell_order.addinfo(msg="Short entry", ticker=data._name)
        buy_order.addinfo(msg="Short takeprofit", ticker=data._name)
        self.orders[data].short.entry = sell_order
        self.orders[data].short.limit = buy_order
    
    def _enter_short_with_stoplimit(self, data, size, stopprice, limitprice):
        """
        Market sell with stoploss and takeprofit
        """
        sell_order, stop_order, limit_order = self.sell_bracket(
            data=data,
            size=size,
            exectype=bt.Order.Market,
            stopprice=stopprice,
            stopexec=bt.Order.Stop,
            limitprice=limitprice,
            limitexec=bt.Order.Limit
        )
        sell_order.addinfo(msg="Short entry", ticker=data._name)
        stop_order.addinfo(msg="Short stoploss", ticker=data._name)
        limit_order.addinfo(msg="Short takeprofit", ticker=data._name)
        self.orders[data].short.entry = sell_order
        self.orders[data].short.stop = stop_order
        self.orders[data].short.limit = limit_order
    
    def calculate_fixed_percent_order_size(self, entry_price, percent=0.95):
        """
        Calculate order size using percentage of account equity
        """
        return self.broker.get_value() * percent / entry_price
    
    def calculate_fixed_risk_order_size(self, entry_price, stop_price, risk_rate=0.02):
        """
        Calculate order size using fixed-risk method
        """
        return self.broker.get_value() * risk_rate / abs(entry_price - stop_price)
    
    def adjust_order_size(self, price, size):
        """
        Adjust order size by checking available cash
        """
        leverage = self.broker.getcommissioninfo(self.data).get_leverage()
        available_cash = self.broker.get_cash()
        needed_cash = price * size / leverage
        if needed_cash >= available_cash:
            # self.log(f"Cash not enough, needed:{needed_cash:.2f} available:{available_cash:.2f}")
            adjusted_size = available_cash * 0.998 * leverage / price
            # self.log(f"Adjust order size, {size} --> {adjusted_size}")
            return adjusted_size
        return size
        
    def next(self):
        raise NotImplementedError