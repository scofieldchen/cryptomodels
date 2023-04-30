import numpy as np
import backtrader as bt

from .super_smoother import SuperSmoother
from .highpass import HighpassFilter


class MyStoch(bt.Indicator):
    """
    Simple stochastic indicator
    
    Lines:
        * stoch
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period
    """
    lines = ("stoch",)
    params = (("period", 14),)
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        rolling_high = bt.talib.MAX(self.data, timeperiod=self.p.period)
        rolling_low = bt.talib.MIN(self.data, timeperiod=self.p.period)
        self.l.stoch = (self.data - rolling_low) / (rolling_high - rolling_low)
        
        
class MyRSI(bt.Indicator):
    """
    Simple relative strength index
    
    Lines:
        * rsi
    
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period
    """
    lines = ("rsi",)
    params = (("period", 10),)
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        self.addminperiod(self.p.period+1)
    
    def next(self):
        prices = self.data.get(size=self.p.period+1)
        
        if np.isnan(prices).any():
            self.l.rsi[0] = np.nan
            return
        
        cu, cd = 0, 0
        for i in range(1, len(prices)):
            if prices[i] > prices[i-1]:
                cu += (prices[i] - prices[i-1])
            if prices[i] < prices[i-1]:
                cd += (prices[i-1] - prices[i])
        if cu + cd == 0:
            self.l.rsi[0] = 0
        else:
            self.l.rsi[0] = cu / (cu + cd)
            
            
class RoofingFilterStoch(bt.Indicator):
    """
    Stochastic indicator altered by roofing filter, by john ehlers
    
    Lines:
        * stoch
        
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period for stochastic
        * hp_period: int, cutoff period for highpass filter
        * ss_period: int, cutoff period for supersmoother
    """
    lines = ("stoch",)
    params = (
        ("period", 20),
        ("hp_period", 48),
        ("ss_period", 10)
    )
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        hp = HighpassFilter(self.data, period=self.p.hp_period)
        smooth_hp = SuperSmoother(hp.lines.highpass, period=self.p.ss_period)
        stoch = MyStoch(smooth_hp.lines.smoother, period=self.p.period)
        smooth_stoch = SuperSmoother(stoch.lines.stoch, period=self.p.ss_period)
        self.l.stoch = smooth_stoch.lines.smoother
        
        
class RoofingFilterRSI(bt.Indicator):
    """
    RSI altered by roofing filter, by john ehlers
    
    Lines:
        * rsi
        
    Inputs:
        * price: any ndarray/line
    
    Params:
        * period: int, lookback period for rsi
        * hp_period: int, cutoff period for highpass filter
        * ss_period: int, cutoff period for supersmoother
    """
    lines = ("rsi",)
    params = (
        ("period", 10),
        ("hp_period", 48),
        ("ss_period", 10)
    )
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        hp = HighpassFilter(self.data, period=self.p.hp_period)
        smooth_hp = SuperSmoother(hp.lines.highpass, period=self.p.ss_period)
        rsi = MyRSI(smooth_hp.lines.smoother, period=self.p.period)
        smooth_rsi = SuperSmoother(rsi.lines.rsi, period=self.p.ss_period)
        self.l.rsi = smooth_rsi.lines.smoother