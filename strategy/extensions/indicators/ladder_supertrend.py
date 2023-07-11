from collections import deque

import backtrader as bt
import numpy as np


class LadderATR(bt.Indicator):
    """
    This indicator shows the upwards and downward volatility of the market.
    It is a moving average of the true range values like the ATR indicator but with a twist!
    For the upwards volatility, only the green candles are taken into account, and for the downwards
    only the red candles are.
    
    Lines:
        * ladder_positive_atr
        * ladder_negative_atr
    
    Inputs:
        * open: ndarray
        * high: ndarray
        * low: ndarray
        * close: ndarray
    
    Params:
        * ma_type: str, 'mean','high','low','median'
        * period: int, lookback period
    """
    lines = ("ladder_positive_atr", "ladder_negative_atr")
    params = (
        ("ma_type", "mean"),
        ("period", 20)
    )
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
        self.open = self.datas[0]
        self.high = self.datas[1]
        self.low = self.datas[2]
        self.close = self.datas[3]
        
        self.tr = bt.talib.TRANGE(self.high, self.low, self.close)
        self.positive_tr = deque(maxlen=self.p.period)
        self.negative_tr = deque(maxlen=self.p.period)
        
    def next(self):
        _open = self.open[0]
        close = self.close[0]
        tr = self.tr[0]
        
        # if inputs has nan then output is nan
        if np.isnan([_open, close, tr]).any():
            self.l.ladder_positive_atr[0] = np.nan
            self.l.ladder_negative_atr[0] = np.nan
            return
        
        # divide upward and downward volatility
        if close > _open:
            self.positive_tr.append(tr)
        else:
            self.negative_tr.append(tr)
        
        # average true range
        self.l.ladder_positive_atr[0] = self.calculate_ma(self.positive_tr, self.p.ma_type)
        self.l.ladder_negative_atr[0] = self.calculate_ma(self.negative_tr, self.p.ma_type)
    
    def calculate_ma(self, arr: deque, ma_type: str) -> float:
        if not arr:
            return np.nan
        
        if ma_type == "mean":
            return np.mean(arr)
        elif ma_type == "high":
            return np.max(arr)
        elif ma_type == "low":
            return np.min(arr)
        elif ma_type == "median":
            return np.median(arr)
        else:
            return np.nan
        

class LadderSupertrend(bt.Indicator):
    """
    Supertrend based on ladder ATR, which could reduce lagging when trend reversal
    
    Lines:
        * direction, 1 - bullish, -1 - bearish
        * supertrend
    
    Inputs:
        * open: ndarray
        * high: ndarray
        * low: ndarray
        * close: ndarray
    
    Params:
        * ma_type: str, 'mean','high','low','median'
        * period: int, lookback period
        * multiplier: float, volatility multiplier
    """
    lines = ("supertrend", "direction")
    params = (
        ("ma_type", "mean"),
        ("period", 20),
        ("multiplier", 2.0)
    )
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
        # get input data
        _open = self.datas[0]
        high = self.datas[1]
        low = self.datas[2]
        self.close = self.datas[3]

        # calculate intermediate variables
        self.ladder_atr = LadderATR(_open, high, low, self.close, ma_type=self.p.ma_type, period=self.p.period)
        self.plus_range = self.ladder_atr.lines.ladder_positive_atr
        self.minus_range = self.ladder_atr.lines.ladder_negative_atr
        self.derived_plus_range = self.plus_range * self.p.multiplier
        self.derived_minus_range = self.minus_range * self.p.multiplier
        self.buy_stop = self.close - self.derived_minus_range
        self.sell_stop = self.close + self.derived_plus_range
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 1
        
    def next(self):
        # set output to nan if input is nan
        if np.isnan([self.close[0], self.buy_stop[0], self.sell_stop[0]]).any():
            self.l.supertrend[0] = np.nan
            self.l.direction[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.direction[0] = 1
            self.l.supertrend[0] = np.nan
        else:
            # update derived plus range and derived minus range
            current_derived_plus_range = self.plus_range[0] * self.p.multiplier
            current_derived_minus_range = self.minus_range[0] * self.p.multiplier
            if self.l.direction[-1] < 0:
                self.derived_plus_range[0] = min(self.derived_plus_range[-1], current_derived_plus_range)
            else:
                self.derived_plus_range[0] = current_derived_plus_range
                
            if self.l.direction[-1] > 0:
                self.derived_minus_range[0] = min(self.derived_minus_range[-1], current_derived_minus_range)
            else:
                self.derived_minus_range[0] = current_derived_minus_range

            # update buy stop and sell stop 
            current_buy_stop = self.close[0] - self.derived_minus_range[0]
            current_sell_stop = self.close[0] + self.derived_plus_range[0]
            if self.l.direction[-1] > 0:
                self.buy_stop[0] = max(self.buy_stop[-1], current_buy_stop)
            else:
                self.buy_stop[0] = current_buy_stop
            if self.l.direction[-1] < 0:
                self.sell_stop[0] = min(self.sell_stop[-1], current_sell_stop)
            else:
                self.sell_stop[0] = current_sell_stop
            
            # update direction
            if self.l.direction[-1] > 0 and self.close[0] < self.buy_stop[0]:
                self.l.direction[0] = -1
            elif self.l.direction[-1] < 0 and self.close[0] > self.sell_stop[0]:
                self.l.direction[0] = 1
            else:
                self.l.direction[0] = self.l.direction[-1]
            
            # update supertrend
            if self.l.direction[-1] > 0:
                self.l.supertrend[0] = self.buy_stop[0]
            else:
                self.l.supertrend[0] = self.sell_stop[0]