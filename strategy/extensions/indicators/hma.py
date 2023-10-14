import math

import backtrader as bt
import numpy as np


class HMA(bt.Indicator):
    """
    Hull Moving Average

    Lines:
        * hma: Hull Moving Average

    Inputs:
        * price: ndarray, usually the close price

    Params:
        * period: int, lookback period for hma
    """

    lines = ("hma",)
    params = (("period", 20),)
    plotinfo = dict(subplot=False)

    def __init__(self):
        self.addminperiod(self.p.period + round(math.sqrt(self.p.period)))

        # calculate hma
        wma1 = bt.talib.WMA(self.data, timeperiod=round(self.p.period / 2))
        wma2 = bt.talib.WMA(self.data, timeperiod=self.p.period)
        wma3 = 2 * wma1 - wma2
        self.l.hma = bt.talib.WMA(wma3, timeperiod=round(math.sqrt(self.p.period)))
