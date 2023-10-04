import backtrader as bt
import numpy as np


class ALMA(bt.Indicator):
    """
    Calculate the Arnaud Legoux Moving Average (ALMA) for a given input 
    series, window size, offset, and sigma.

    Lines:
        * alma
    
    Inputs: 
        * price: ndarray, usually the close price
    
    Params:
        * window: int, window size for the moving average
        * offset: float, offset for the moving average
        * sigma: float, sigma for the moving average
    """
    lines = ("alma", )
    params = (
        ("window", 9),
        ("offset", 0.85),
        ("sigma", 6.0)
    )
    plotinfo = dict(plot=True, subplot=False)

    def __init__(self):
        self.addminperiod(self.p.window)

        self.m = self.p.offset * (self.p.window - 1)
        self.s = self.p.window / self.p.sigma
        weights = np.zeros(self.p.window)

        for i in range(self.p.window):
            weight = np.exp(-1 * np.power(i - self.m, 2) / (2 * np.power(self.s, 2)))
            weights[i] = weight

        norm = np.sum(weights)
        self.weights = weights / norm
    
    def next(self):
        prices = self.data.get(size=self.p.window)

        # if input has nan then output is nan
        if np.isnan(prices).any():
            self.l.alma[0] = np.nan
            return
        
        # calculate alma
        self.l.alma[0] = np.sum(prices * self.weights)