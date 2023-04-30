import numpy as np
import backtrader as bt


class SuperSmootherTwoPole(bt.Indicator):
    """
    Super smoother(two pole) by john ehlers
    
    Lines:
        * smoother
        
    Inputs:
        * price: any ndarray/line
        
    Params:
        * period: int, cutoff period
    """
    lines = ("smoother",)
    params = (("period", 10),)
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.a = np.exp(-1.414*np.pi/self.p.period)
        self.b = 2*self.a*np.cos(1.414*np.pi/self.p.period)
        self.c2 = self.b
        self.c3 = -self.a*self.a
        self.c1 = 1-self.c2-self.c3
                
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 2
                
    def next(self):
        # set output to nan if input is nan
        if np.isnan(self.data[0]):
            self.l.smoother[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.smoother[0] = self.data[0]
        else:
            self.l.smoother[0] = self.c1*(self.data[0]+self.data[-1])/2 \
                                 + self.c2*self.l.smoother[-1] \
                                 + self.c3*self.l.smoother[-2]


class SuperSmootherThreePole(bt.Indicator):
    """
    Super smoother(three pole) by john ehlers
    
    Lines:
        * smoother
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, cutoff period
    """
    lines = ("smoother",)
    params = (("period", 10),)
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.a = np.exp(-np.pi/self.p.period)
        self.b = 2*self.a*np.cos(1.738*np.pi/self.p.period)
        self.c = self.a*self.a
        self.d2 = self.b+self.c
        self.d3 = -(self.c+self.b*self.c)
        self.d4 = self.c*self.c
        self.d1 = 1-self.d2-self.d3-self.d4
        
        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0
        
        # how many lags does recursive operation needs
        self.max_lag = 3
        
    def next(self):
        # set output to nan if input is nan
        if np.isnan(self.data[0]):
            self.l.smoother[0] = np.nan
            return
        
        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False
        
        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.smoother[0] = self.data[0]
        else:
            self.l.smoother[0] = self.d1*(self.data[0]+self.data[-1])/2 \
                                 + self.d2*self.l.smoother[-1] \
                                 + self.d3*self.l.smoother[-2] \
                                 + self.d4*self.l.smoother[-3]

                
class SuperSmoother(bt.Indicator):
    """
    Super smoother by john ehlers
    
    Lines:
        * smoother
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, cutoff period
        * method: str, one of ('two_pole', 'three_pole'), 2 Pole Smoother is considered as a better
            approximation of price, 3 Pole Smoother has superior smoothing
            
    """
    lines = ("smoother",)
    params = (("period", 10), ("method", "two_pole"))
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        if self.p.method == "two_pole":
            res = SuperSmootherTwoPole(self.data, period=self.p.period)
            self.l.smoother = res.lines.smoother
        elif self.p.method == "three_pole":
            res = SuperSmootherThreePole(self.data, period=self.p.period)
            self.l.smoother = res.lines.smoother
        else:
            raise ValueError(f"Invalid method, should be one of ('two_pole', 'three_pole')")