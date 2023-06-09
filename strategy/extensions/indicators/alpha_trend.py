import backtrader as bt
import numpy as np


class AlphaTrend(bt.Indicator):
    """
    Alpha trend indicator
    
    Lines:
        * alpha_trend
        * upward_moves
        * downward_moves
    
    Inputs:
        * high: ndarray/line
        * low: ndarray/line
        * close: ndarray/line
    
    Params:
        * period: int, lookback period of AlphaTrend
        * multiplier: float, ATR multiplier
    """
    lines = ("alpha_trend", "upward_moves", "downward_moves")
    params = (
        ("period", 14),
        ("multiplier", 3.0)
    )
    plotinfo = dict(plot=True, subplot=True)
    plotlines = dict(
        alpha_trend=dict(_plotskip=True),
        upward_moves=dict(color="green"),
        downward_moves=dict(color="red")
    )
    
    def __init__(self):
        # required lookback period
        self.addminperiod(self.p.period)
        
        # upperband and lowerband
        high = self.datas[0]
        low = self.datas[1]
        close = self.datas[2]
        self.atr = bt.talib.ATR(high, low, close, timeperiod=self.p.period)
        self.rsi = bt.talib.RSI(close, timeperiod=self.p.period)
        self.lowerband = low - self.atr*self.p.multiplier
        self.upperband = high + self.atr*self.p.multiplier
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # recursive calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 2
        
    def next(self):
        rsi = self.rsi[0]
        lowerband = self.lowerband[0]
        upperband = self.upperband[0]
        
        # set output to nan if input is nan
        if np.isnan([rsi, lowerband, upperband]).any():
            self.l.alpha_trend[0] = np.nan
            self.l.upward_moves[0] = np.nan
            self.l.downward_moves[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
            
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.alpha_trend[0] = self.datas[2][0]
            self.l.upward_moves[0] = 0
            self.l.downward_moves[0] = 0
        else:
            # determine alpha trend
            if rsi >= 50:
                if lowerband < self.l.alpha_trend[-1]:
                    self.l.alpha_trend[0] = self.l.alpha_trend[-1]
                else:
                    self.l.alpha_trend[0] = lowerband
            else:
                if upperband > self.l.alpha_trend[-1]:
                    self.l.alpha_trend[0] = self.l.alpha_trend[-1]
                else:
                    self.l.alpha_trend[0] = upperband
            
            # upward and downward movements
            # upward moves > 0, bullish trend, downward moves > 0, bearish trend
            # prev upward moves == 0 and current upward moves > 0 --> buy signal
            # prev downward moves == 0 and current downward moves > 0 --> sell signal
            if self.l.alpha_trend[0] > self.l.alpha_trend[-2]:
                self.l.upward_moves[0] = self.l.upward_moves[-1] + 1
                self.l.downward_moves[0] = 0
            elif self.l.alpha_trend[0] < self.l.alpha_trend[-2]:
                self.l.upward_moves[0] = 0
                self.l.downward_moves[0] = self.l.downward_moves[-1] + 1
            else:
                self.l.upward_moves[0] = self.l.upward_moves[-1]
                self.l.downward_moves[0] = self.l.downward_moves[-1]