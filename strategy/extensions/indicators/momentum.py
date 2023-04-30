import backtrader as bt
import numpy as np
from scipy.stats import linregress


class Momentum(bt.Indicator):
    lines = ("slope", "r2", "adjusted_slope")
    params = (("period", 200), ("bars_per_year", 365))
    plotinfo = dict(plot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
    def next(self):
        prices = self.data.close.get(size=self.p.period)
        
        any_zero = len(prices) > np.count_nonzero(prices)
        any_nan = np.isnan(prices).any()
        
        if any_zero or any_nan:
            slope = r2 = adjusted_slope = np.nan
        else:
            y = np.log(prices)
            x = np.arange(len(y))
            slope, _, rvalue, *_ = linregress(x, y)
            r2 = rvalue ** 2
            if slope >= 0:
                adjusted_slope = (1+slope)**self.p.bars_per_year * r2
            else:
                adjusted_slope = (1+slope)**self.p.bars_per_year * (1-r2)
        
        self.l.slope[0] = slope
        self.l.r2[0] = r2
        self.l.adjusted_slope[0] = adjusted_slope