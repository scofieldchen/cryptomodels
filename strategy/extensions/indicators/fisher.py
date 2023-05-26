import numpy as np
import backtrader as bt


def _round(x: float) -> float:
    if x > 0.99:
        out = 0.999
    elif x < -0.99:
        out = -0.999
    else:
        out = x
    return out


class FisherTransform(bt.Indicator):
    """
    The Fisher Transform is a technical indicator that converts price
    to Gaussian normal distribution and signals when prices move
    significantly by referencing recent price data. Information provided
    by the Fisher Transform can help identify reversals or big changes
    in asset pricing. Ultimately, this indicator can be used to determine
    trends and underscore key price moves within said trends.
    
    Author: John ehlers
    
    Lines:
        * value
        * fisher
        
    Inputs:
        * price: any ndarray/line
        
    Params:
        * period: int, lookback period of transformation
    """
    lines = ("value", "fisher")
    params = (("period", 9),)
    plotinfo = dict(plot=True, subplot=True)
    plotlines = dict(value=dict(_plotskip=True))
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
        self.hh = bt.talib.MAX(self.data, timeperiod=self.p.period)
        self.ll = bt.talib.MIN(self.data, timeperiod=self.p.period)
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 1
    
    def next(self):
        # set output to nan if input is nan
        has_na = np.isnan([self.data[0], self.hh[0], self.ll[0]]).any()
        if has_na:
            self.l.value[0] = np.nan
            self.l.fisher[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
            
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.value[0] = 0.0
            self.l.fisher[0] = 0.0
        else:
            value = 0.66*((self.data[0]-self.ll[0])/(self.hh[0]-self.ll[0])-0.5) + 0.67*self.l.value[-1]
            self.l.value[0] = _round(value)
            self.l.fisher[0] = 0.5*np.log((1+self.l.value[0])/(1-self.l.value[0])) + 0.5*self.l.fisher[-1]