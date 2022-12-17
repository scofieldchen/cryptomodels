import math

import backtrader as bt
import numpy as np


class TrendFilter(bt.Indicator):
    """
    Trend filter to determine market regime, regime = 1 indicates bullish,
    regime = -1 indicates bearish
    """
    lines = ("regime",)
    params = (
        ("model", "single_ema"),  # one of ('single_ema', 'double_ema', 'hma')
        ("fast_ema_period", 50),
        ("slow_ema_period", 200),
        ("hma_period", 200),
        ("hma_lag", 2)
    )
    plotinfo = dict(subplot=True)
    
    def __init__(self):
        min_period = max(self.p.slow_ema_period, self.p.hma_period+self.p.hma_lag)
        self.addminperiod(min_period)
        
        # replace 0 with np.nan if any
        closes = bt.If(self.data.close > 0, self.data.close, np.nan)
        
        # market regime
        # if indicator value is nan, the comparison output must be nan
        # use indicator > float("-inf") to determine if the indicator is valid or not
        if self.p.model == "single_ema":
            ema = bt.talib.EMA(closes, timeperiod=self.p.slow_ema_period)
            valid_inputs = ema > float("-inf")
            self.l.regime = bt.If(bt.And(valid_inputs, closes >= ema), 1, np.nan)
            self.l.regime = bt.If(bt.And(valid_inputs, closes < ema), -1, self.l.regime)
        
        elif self.p.model == "double_ema":
            fast_ema = bt.talib.EMA(closes, timeperiod=self.p.fast_ema_period)
            slow_ema = bt.talib.EMA(closes, timeperiod=self.p.slow_ema_period)
            valid_inputs = slow_ema > float("-inf")
            self.l.regime = bt.If(bt.And(valid_inputs, fast_ema >= slow_ema), 1, np.nan)
            self.l.regime = bt.If(bt.And(valid_inputs, fast_ema < slow_ema), -1, self.l.regime)
        
        elif self.p.model == "hma":
            wma1 = bt.talib.WMA(closes, timeperiod=round(self.p.hma_period/2))
            wma2 = bt.talib.WMA(closes, timeperiod=self.p.hma_period)
            wma3 = 2 * wma1 - wma2
            hma = bt.talib.WMA(wma3, timeperiod=round(math.sqrt(self.p.hma_period)))
            valid_inputs = hma(-self.p.hma_lag) > float("-inf")
            self.l.regime = bt.If(bt.And(valid_inputs, hma >= hma(-self.p.hma_lag)), 1, np.nan)
            self.l.regime = bt.If(bt.And(valid_inputs, hma < hma(-self.p.hma_lag)), -1, self.l.regime)
        
        else:
            raise ValueError(f"TrendFilter: invalid model value")