import backtrader as bt
import numpy as np


class PriceDeviation(bt.Indicator):
    """
    Price deviation from exponential moving average, scaled by zscore
    """
    lines = ("zscore", )
    params = (
        ("ma_period", 200),
        ("zscore_period", 200)
    )
    plotinfo = dict(subplot=True)
    
    def __init__(self):
        # replace 0 with np.nan if any
        close = bt.If(self.data.close > 0, self.data.close, np.nan)
        
        # price deviation from EMA
        ema = bt.talib.EMA(close, timeperiod=self.p.ma_period)
        spread = close - ema
        
        # zscore
        spread_mean = bt.talib.SMA(spread, timeperiod=self.p.zscore_period)
        spread_std = bt.talib.STDDEV(spread, timeperiod=self.p.zscore_period, nbdev=1.0)
        self.l.zscore = (spread - spread_mean) / spread_std