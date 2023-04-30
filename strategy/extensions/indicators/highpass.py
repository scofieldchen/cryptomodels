import numpy as np
import backtrader as bt


class HighpassFilter(bt.Indicator):
    """
    Highpass filter by john ehlers
    
    Lines:
        * highpass
    
    Inputs:
        * price: any ndarray/line
        
    Params:
        * period: int, cutoff period
    """
    lines = ("highpass",)
    params = (("period", 10),)
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        const = 0.707*2*np.pi
        self.alpha = (np.cos(const/self.p.period) + np.sin(const/self.p.period) - 1) / np.cos(const/self.p.period)
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 2
        
    def next(self):
        # set output to nan if input is nan
        if np.isnan(self.data[0]):
            self.l.highpass[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.highpass[0] = 0
        else:
            self.l.highpass[0] = (1-self.alpha/2)*(1-self.alpha/2)*(self.data[0]-2*self.data[-1]+self.data[-2]) \
                                  + 2*(1-self.alpha)*self.l.highpass[-1] \
                                  - (1-self.alpha)*(1-self.alpha)*self.l.highpass[-2]