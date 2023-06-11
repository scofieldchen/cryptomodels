import backtrader as bt
import numpy as np


class AdaptiveGaussianMovingAverage(bt.Indicator):
    """
    The Adaptive Gaussian Moving Average (AGMA) is a versatile technical indicator
    that combines the concept of a Gaussian Moving Average (GMA) with adaptive
    parameters based on market volatility. The indicator aims to provide a smoothed
    trend line that dynamically adjusts to different market conditions, offering a more
    responsive analysis of price movements.
    
    Lines:
        * gma
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period of GMA
        * adaptive: bool, whether to use adaptive volatility
        * vol_period: int, lookback period of stdev
        * vol_factor: float, if adaptive is false then use this value
            to calculate volatility
    """
    lines = ("gma",)
    params = (
        ("period", 100),
        ("adaptive", True),
        ("vol_period", 20),
        ("vol_factor", 2.0)
    )
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        max_period = max(self.p.period, self.p.vol_period)
        self.addminperiod(max_period)
        
    def next(self):
        prices = self.data.get(size=self.p.period)
        
        # if input has nan then output is nan
        if np.isnan(prices).any():
            self.l.gma[0] = np.nan
            return
        
        if self.p.adaptive:
            sigma = np.std(self.data.get(size=self.p.vol_period))
        else:
            sigma = self.p.vol_factor
        
        # get last n bars in reversed order to simplify calculation
        reversed_prices = prices[::-1]

        t = np.arange(self.p.period)
        weight = np.exp(-((t-(self.p.period-1))/(2*sigma))**2/2)
        cummax = np.maximum.accumulate(reversed_prices)
        cummin = np.minimum.accumulate(reversed_prices)
        value = cummax + cummin
        
        gma = np.sum(value*weight)
        sum_weight = np.sum(weight)
        self.l.gma[0] = gma / sum_weight / 2