import backtrader as bt


class SuperTrendBand(bt.Indicator):
    """
    Helper indicator for SuperTrend Indicator
    """
    lines = ("basic_ub", "basic_lb", "final_ub", "final_lb")
    params = (("period", 10), ("multiplier", 3.0))
    
    def __init__(self):
        self.atr = bt.indicators.ATR(self.data, period=self.p.period)
        self.l.basic_ub = ((self.data.high + self.data.low) / 2) + (self.atr * self.p.multiplier)
        self.l.basic_lb = ((self.data.high + self.data.low) / 2) - (self.atr * self.p.multiplier)
        
    def next(self):
        if len(self)-1 == self.p.period:
            self.l.final_ub[0] = self.l.basic_ub[0]
            self.l.final_lb[0] = self.l.basic_lb[0]
        else:
            # update final upper band
            if self.l.basic_ub[0] < self.l.final_ub[-1] or self.data.close[-1] > self.l.final_ub[-1]:
                self.l.final_ub[0] = self.l.basic_ub[0]
            else:
                self.l.final_ub[0] = self.l.final_ub[-1]
            # update final lower band
            if self.l.basic_lb[0] > self.l.final_lb[-1] or self.data.close[-1] < self.l.final_lb[-1]:
                self.l.final_lb[0] = self.l.basic_lb[0]
            else:
                self.l.final_lb[0] = self.l.final_lb[-1]
                

class SuperTrend(bt.Indicator):
    """
    Super Trend indicator
    """
    lines = ("supertrend", )
    params = (("period", 10), ("multiplier", 3.0))
    plotinfo = dict(subplot=False)
    
    def __init__(self):
        self.stb = SuperTrendBand(self.data, period=self.p.period, multiplier=self.p.multiplier)
        
    def next(self):
        if len(self)-1 == self.p.period:
            self.l.supertrend[0] = self.stb.final_ub[0]
            return
        
        if self.l.supertrend[-1] == self.stb.final_ub[-1]:
            if self.data.close[0] <= self.stb.final_ub[0]:
                self.l.supertrend[0] = self.stb.final_ub[0]
            else:
                self.l.supertrend[0] = self.stb.final_lb[0]
                
        if self.l.supertrend[-1] == self.stb.final_lb[-1]:
            if self.data.close[0] >= self.stb.final_lb[0]:
                self.l.supertrend[0] = self.stb.final_lb[0]
            else:
                self.l.supertrend[0] = self.stb.final_ub[0]