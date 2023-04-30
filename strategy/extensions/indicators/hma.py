import math

import backtrader as bt
import numpy as np


class HMA(bt.Indicator):
    """
    Hull Moving Average
    """
    lines = ("hma",)
    params = (("period", 20),)
    plotinfo = dict(subplot=False)
    
    def __init__(self):
        self.addminperiod(self.p.period + round(math.sqrt(self.p.period)))
        
        # replace 0 with np.nan if any
        closes = bt.If(self.data.close > 0, self.data.close, np.nan)
        
        # calculate hma
        wma1 = bt.talib.WMA(closes, timeperiod=round(self.p.period/2))
        wma2 = bt.talib.WMA(closes, timeperiod=self.p.period)
        wma3 = 2 * wma1 - wma2
        self.l.hma = bt.talib.WMA(wma3, timeperiod=round(math.sqrt(self.p.period)))