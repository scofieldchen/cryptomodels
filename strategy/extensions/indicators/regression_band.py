import backtrader as bt
import numpy as np


class LinearRegressionBand(bt.Indicator):
    """
    Linear regression band by RafaelZioni
    
    https://www.tradingview.com/script/wwWnxGus-Linear-Regression-Trend-bands/
    
    Lines:
        * middle
        * upper
        * lower
    
    Inputs:
        * price: any ndarray/line
        
    Params:
        * period: int, lookback period of linear regression
        * factor: float, volatility factor to calculate upper and lower band
    """
    lines = ("middle", "upper", "lower")
    params = (
        ("period", 100),
        ("factor", 2.5)
    )
    plotinfo = dict(plot=True, subplot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period)
    
    def next(self):
        y = self.data.get(size=self.p.period)
        
        # if input series has NA, then indicator output is na
        if np.isnan(y).any():
            self.l.middle[0] = np.nan
            self.l.upper[0] = np.nan
            self.l.lower[0] = np.nan
            return
        
        # calculate regression slope and intercept, least squares method
        # https://www.mathsisfun.com/data/least-squares-regression.html
        x = np.arange(len(y))
        sum_x = np.sum(x)
        sum_y = np.sum(y)
        sum_x2 = np.sum(x*x)
        sum_xy = np.sum(x*y)
        slope = (self.p.period*sum_xy - sum_x*sum_y)/(self.p.period*sum_x2 - sum_x*sum_x)
        intercept = (sum_y-slope*sum_x)/self.p.period
        
        # calculate RSS
        fitted = intercept + slope*x
        rss = np.sum((y-fitted)**2)
        
        # indicator outputs
        deviation = self.p.factor * np.sqrt(rss/(self.p.period-1))
        midline = intercept + slope/(self.p.period-1)
        self.l.middle[0] = midline
        self.l.upper[0] = midline + deviation
        self.l.lower[0] = midline - deviation