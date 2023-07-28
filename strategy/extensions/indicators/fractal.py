import backtrader as bt
import numpy as np


class FractalBand(bt.Indicator):
    """
    Fractal up/down to determine short-term resistence/support levels
    
    Lines:
        * up
        * down
    
    Inputs:
        * high: any ndarray
        * low: any ndarray
        * volume: any ndarray
    
    Params:
        * period: int, lookback period to calculate MA of volume
    """
    lines = ("up", "down")
    params = (("period", 60),)
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
        # reference to input series
        high = self.datas[0]
        low = self.datas[1]
        volume = self.datas[2]
        
        mavolume = bt.talib.SMA(volume, timeperiod=self.p.period)
        
        self.uptrend = bt.And(
            high(-3) > high(-4), high(-4) > high(-5), high(-2) < high(-3),
            high(-1) < high(-2), volume(-3) > mavolume(-3)
        )
        
        self.dntrend = bt.And(
            low(-3) < low(-4), low(-4) < low(-5), low(-2) > low(-3),
            low(-1) > low(-2), volume(-3) > mavolume(-3)
        )
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 1
        
    def next(self):
        # set output to nan if input is nan
        uptrend = self.uptrend[0]
        dntrend = self.dntrend[0]
        prev_high = self.datas[0][-3]
        prev_low = self.datas[1][-3]
        
        if np.isnan([uptrend, dntrend, prev_high, prev_low]).any():
            self.l.up[0] = np.nan
            self.l.down[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.up[0] = np.nan
            self.l.down[0] = np.nan
        else:
            if uptrend:
                self.l.up[0] = prev_high
            else:
                self.l.up[0] = self.l.up[-1]
            if dntrend:
                self.l.down[0] = prev_low
            else:
                self.l.down[0] = self.l.down[-1]