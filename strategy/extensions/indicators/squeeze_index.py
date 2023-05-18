import backtrader as bt
import numpy as np


class PriceEnvelope(bt.Indicator):
    """
    First part calculation of squeeze index
    """
    lines = ("max", "min", "diff")
    params = (("convergence", 50),)
    plotinfo = dict(plot=False)
    
    def __init__(self):
        self.max_value = 0.0
        self.min_value = 0.0
    
    def next(self):
        price = self.data[0]
        
        # if input is NA then indicator should be NA
        if np.isnan(price):
            self.l.max[0] = np.nan
            self.l.min[0] = np.nan
            self.l.diff[0] = np.nan
            return
        
        self.max_value = self.max_value - (self.max_value-price)/self.p.convergence
        self.min_value = self.min_value + (price-self.min_value)/self.p.convergence
        self.max_value = max(self.max_value, price)
        self.min_value = min(self.min_value, price)
        
        self.l.max[0] = self.max_value
        self.l.min[0] = self.min_value
        self.l.diff[0] = np.log(self.max_value - self.min_value)


class SqueezeIndex(bt.Indicator):
    """
    The Squeeze Index aims to measure the action of price being squeezed,
    and is expressed as a percentage, with higher values suggesting prices
    are subject to a higher degree of compression
    
    Author: LuxAlgo
    
    Prices being squeezed refer to the action of price being compressed
    within a tightening area. Prices in a tight area logically indicate a period of
    stationarity, price breaking out of this area will generally indicate
    the trader whether to buy or sell depending on the breakout direction.
    
    The convergence factor and length settings both play an important role
    in the returned indicator values. A convergence factor greater than the
    period value will detect more squeezed prices area, while a period greater than
    the convergence will return fewer detected squeezed areas.

    We recommend using a convergence factor equal to the period setting or a convergence factor twice as high.
    
    Lines
        * index
    
    Inputs
        * price: any ndarray/line
    
    Params
        * convergence: int, Convergence factor of exponential envelopes
        * period: int, lookback period of indicator
    """
    lines = ("index",)
    params = (
        ("convergence", 50),
        ("period", 20)
    )
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        self.addminperiod(self.p.period)
        
        envelope = PriceEnvelope(self.data, convergence=self.p.convergence)
        self.diff = envelope.lines.diff
    
    def next(self):
        diffs = self.diff.get(size=self.p.period)
        
        if np.isnan(diffs).any():
            self.l.index[0] = np.nan
            return
        
        x = np.arange(len(diffs))
        corr = np.corrcoef(diffs, x)[0, 1]
        self.l.index[0] = -50*corr + 50