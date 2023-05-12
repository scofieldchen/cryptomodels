import backtrader as bt


class PriceDeviation(bt.Indicator):
    """
    Price deviation from exponential moving average, scaled by zscore
    
    Lines:
        * zscore
        * smooth_zscore
    
    Inputs:
        * price: any ndarray/line
        
    Params:
        * ma_period: int, lookback period of EMA
        * zscore_period: int, lookback period of zscore
        * smooth_period: int, smoothing window of zscore
    """
    lines = ("zscore", "smooth_zscore")
    params = (
        ("ma_period", 200),
        ("zscore_period", 200),
        ("smooth_period", 5)
    )
    plotinfo = dict(plot=True, subplot=True, plothlines=[-2, -1, 1, 2])
    plotlines = dict(zscore=dict(_plotskip=True))
    
    def __init__(self):
        required_bars = self.p.ma_period + self.p.zscore_period + self.p.smooth_period
        self.addminperiod(required_bars)
        
        ema = bt.talib.EMA(self.data, timeperiod=self.p.ma_period)
        spread = self.data - ema
        spread_mean = bt.talib.SMA(spread, timeperiod=self.p.zscore_period)
        spread_std = bt.talib.STDDEV(spread, timeperiod=self.p.zscore_period, nbdev=1.0)
        self.l.zscore = (spread - spread_mean) / spread_std
        self.l.smooth_zscore = bt.talib.EMA(self.l.zscore, timeperiod=self.p.smooth_period)