import backtrader as bt
import numpy as np


class RangeFilter(bt.Indicator):
    """
    Range filter indicator
    
    Lines:
        * range_filter
        * upper_band
        * lower_band
        * upward_moves
        * downward_moves
        
    Inputs:
        * price: any ndarray/line
        
    Params:
        * period: int, lookback period
        * multiplier: float, range multiplier
    """
    lines = (
        "range_filter", "upper_band", "lower_band",
        "upward_moves", "downward_moves"
    )
    params = (("period", 100), ("multiplier", 3.0))
    plotinfo = dict(plot=True, subplot=True)
    plotlines = dict(
        range_filter=dict(_plotskip=True),
        upper_band=dict(_plotskip=True),
        lower_band=dict(_plotskip=True),
        upward_moves=dict(color="green"),
        downward_moves=dict(color="red")
    )
    
    def __init__(self):
        # required lookback period
        wperiod = 2*self.p.period - 1
        self.addminperiod(self.p.period + wperiod)
        
        # calculate smooth range
        absdiff = abs(self.data - self.data(-1))
        avg_range = bt.talib.EMA(absdiff, timeperiod=self.p.period)
        self.smooth_range = bt.talib.EMA(avg_range, timeperiod=wperiod) * self.p.multiplier
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # recursive calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 1
        
    def next(self):
        # set output to nan if input is nan
        if np.isnan([self.data[0], self.smooth_range[0]]).any():
            self.l.range_filter[0] = np.nan
            self.l.upper_band[0] = np.nan
            self.l.lower_band[0] = np.nan
            self.l.upward_moves[0] = np.nan
            self.l.downward_moves[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
            
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.range_filter[0] = self.data[0]
            self.l.upper_band[0] = self.data[0] + self.smooth_range[0]
            self.l.lower_band[0] = self.data[0] - self.smooth_range[0]
            self.l.upward_moves[0] = 0
            self.l.downward_moves[0] = 0
        else:
            # range filter(middle line)
            if self.data[0] > self.l.range_filter[-1]:
                if self.data[0] - self.smooth_range[0] < self.l.range_filter[-1]:
                    self.l.range_filter[0] = self.l.range_filter[-1]
                else:
                    self.l.range_filter[0] = self.data[0] - self.smooth_range[0]
            else:
                if self.data[0] + self.smooth_range[0] > self.l.range_filter[-1]:
                    self.l.range_filter[0] = self.l.range_filter[-1]
                else:
                    self.l.range_filter[0] = self.data[0] + self.smooth_range[0]
            
            # upperband and lowerband
            self.l.upper_band[0] = self.l.range_filter[0] + self.smooth_range[0]
            self.l.lower_band[0] = self.l.range_filter[0] - self.smooth_range[0]
            
            # upward and downward movements
            # upward moves > 0, bullish trend, downward moves > 0, bearish trend
            # prev upward moves == 0 and current upward moves > 0 --> buy signal
            # prev downward moves == 0 and current downward moves > 0 --> sell signal
            if self.l.range_filter[0] > self.l.range_filter[-1]:
                self.l.upward_moves[0] = self.l.upward_moves[-1] + 1
                self.l.downward_moves[0] = 0
            elif self.l.range_filter[0] < self.l.range_filter[-1]:
                self.l.upward_moves[0] = 0
                self.l.downward_moves[0] = self.l.downward_moves[-1] + 1
            else:
                self.l.upward_moves[0] = self.l.upward_moves[-1]
                self.l.downward_moves[0] = self.l.downward_moves[-1]