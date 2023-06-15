import backtrader as bt
import numpy as np


class AggregateMedian(bt.Indicator):
    """
    This indicator recursively finds the average of all close medians under your
    chosen length. This can be very, very helpful for analyzing trends where a moving
    average or a normal median would produce a bunch of false signals.
    
    Lines:
        * agg_median
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period
    """
    lines = ("agg_median",)
    params = (("period", 100),)
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
    def next(self):
        prices = self.data.get(size=self.p.period)
        
        # if input has nan then output is nan
        if np.isnan(prices).any():
            self.l.agg_median[0] = np.nan
            return
        
        # aggregate medians
        reversed_prices = prices[::-1]
        cummax = np.maximum.accumulate(reversed_prices)
        cummin = np.minimum.accumulate(reversed_prices)
        cummid = (cummax + cummin) / 2
        self.l.agg_median[0] = np.sum(cummid) / self.p.period