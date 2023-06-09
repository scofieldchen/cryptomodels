import backtrader as bt


class DMACD(bt.Indicator):
    """
    Double Moving Average Convergence/Divergence
    
    Lines:
        * value
    
    Inputs
        * price: any ndarray/line
    
    Params
        * fast_period: int, lookback period of FastMA
        * slow_period: int, lookback period of SlowMA
        * diff_period: int, lookback period of changing signs
    """
    lines = ("value",)
    params = (
        ("fast_period", 50),
        ("slow_period", 200),
        ("diff_period", 1)
    )
    plotinfo = dict(plot=True, subplot=True)
    
    def __init__(self):
        self.addminperiod(self.p.slow_period+self.p.diff_period)
        
        fastma = bt.talib.EMA(self.data, timeperiod=self.p.fast_period)
        slowma = bt.talib.EMA(self.data, timeperiod=self.p.slow_period)
        fastma_diff = fastma - fastma(-self.p.diff_period)
        slowma_diff = slowma - slowma(-self.p.diff_period)
        conv = bt.If(bt.And(fastma_diff > 0, slowma_diff > 0), 1, 0)
        conv = bt.If(bt.And(fastma_diff < 0, slowma_diff < 0), -1, conv)
        self.l.value = conv