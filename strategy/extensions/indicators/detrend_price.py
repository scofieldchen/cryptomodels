import math

import backtrader as bt

from .alma import ALMA
from .fisher import FisherTransform


class DetrendPriceReversion(bt.Indicator):
    """
    Calculating the distance of price deviation from the Moving average,
    and then applying the Fischer Transform to capture cyclical fluctuations,
    the indicator is able to recognize trend reversals ahead of time

    Lines:
        * detrend_price: distance of price deviation from the Moving average
        * smooth_detrend_price: smooth detrend price by ALMA
        * fisher: Fischer Transform
        * regime: 1 for uptrend, 0 for neutral, -1 for downtrend

    Inputs:
        * price: ndarray, usually the close price

    Params:
        * period: int, lookback period for moving average
        * smooth_period: int, lookback period for ALMA
        * fisher_period: int, lookback period for Fischer Transform
    """

    lines = ("detrend_price", "smooth_detrend_price", "fisher", "regime")
    params = (
        ("period", 100),
        ("smooth_period", 100),
        ("fisher_period", 10),
    )
    plotinfo = dict(plot=False)

    def __init__(self):
        period_adjusted = math.floor(self.p.period / 2) + 1
        self.addminperiod(period_adjusted + self.p.smooth_period + self.p.fisher_period)

        # Price deviation from the Moving average
        ema = bt.talib.EMA(self.data, timeperiod=period_adjusted)
        self.l.detrend_price = self.data - ema(-period_adjusted)

        # Smooth detrend price by ALMA
        self.l.smooth_detrend_price = ALMA(
            self.l.detrend_price, window=self.p.smooth_period, offset=0.85, sigma=6.0
        )

        # Fischer Transform
        self.l.fisher = FisherTransform(
            self.l.smooth_detrend_price, period=self.p.fisher_period
        ).lines.fisher

        # Trend regime, 1 for uptrend, 0 for neutral, -1 for downtrend
        bullish_condition_1 = self.l.fisher > self.l.fisher(-1)
        bullish_condition_2 = bt.And(
            self.l.fisher > 0, self.l.fisher >= self.l.fisher(-1)
        )
        bullish_condition = bt.Or(bullish_condition_1, bullish_condition_2)

        bearish_condition_1 = self.l.fisher < self.l.fisher(-1)
        bearish_condition_2 = bt.And(
            self.l.fisher < 0, self.l.fisher <= self.l.fisher(-1)
        )
        bearish_condition = bt.Or(bearish_condition_1, bearish_condition_2)

        self.l.regime = bt.If(bullish_condition, 1, bt.If(bearish_condition, -1, 0))
