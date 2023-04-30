import numpy as np
import backtrader as bt


class LowpassFilter(bt.Indicator):
    """
    Lowpass filter by john ehlers
    
    Lines:
        * lowpass
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, cutoff period, suppress high frequency components 
            with cycle length lower than this value
    """
    lines = ("lowpass",)
    params = (("period", 10),)
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.a = 2.0 / (1+self.p.period)
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 2
        
    def next(self):
        # set output to nan if input is nan
        if np.isnan(self.data[0]):
            self.l.lowpass[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.lowpass[0] = self.data[0]
        else:
            self.l.lowpass[0] = (self.a-0.25*self.a*self.a)*self.data[0] \
                                + 0.5*self.a*self.a*self.data[-1] \
                                - (self.a-0.75*self.a*self.a)*self.data[-2] \
                                + (2.-2.*self.a)*self.l.lowpass[-1] \
                                - (1.-self.a)*(1.-self.a)*self.l.lowpass[-2]
