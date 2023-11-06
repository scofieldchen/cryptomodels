import backtrader as bt
import numpy as np


class SmoothRange(bt.Indicator):
    """Calculate the Smooth Range indicator.

    Lines:
        * smooth_range

    Inputs:
        * price: ndarray, normally close price

    Params:
        * period: int, sampling period
        * multiplier: float, range multiplier
    """

    lines = ("smooth_range",)
    params = (
        ("period", 50),
        ("multiplier", 3.0),
    )
    plotinfo = dict(plot=True, subplot=True)

    def __init__(self):
        self.addminperiod(self.p.period)

        window = self.p.period * 2 - 1
        absolute_diff = abs(self.data - self.data(-1))
        avg_range = bt.talib.EMA(absolute_diff, timeperiod=self.p.period)
        self.l.smooth_range = (
            bt.talib.EMA(avg_range, timeperiod=window) * self.p.multiplier
        )


class VolumeRangeFilter(bt.Indicator):
    """Calculate the Volume Range Filter indicator.

    Lines:
        * filter
        * upper_band
        * lower_band
        * regime: 1 for uptrend, -1 for downtrend, 0 for no trend

    Inputs:
        * price: ndarray, normally close price
        * volume: ndarray, normally volume in base currency

    Params:
        * period: int, sampling period
        * multiplier: float, range multiplier
    """

    lines = ("filter", "upper_band", "lower_band", "regime")
    params = (
        ("period", 50),
        ("multiplier", 3.0),
    )
    plotinfo = dict(plot=True, subplot=False)

    def __init__(self):
        self.addminperiod(self.p.period)

        self.price = self.datas[0]
        self.volume = self.datas[1]
        self.smooth_range = SmoothRange(
            self.price, period=self.p.period, multiplier=self.p.multiplier
        )

        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0

        # how many lags does recursive operation needs
        self.max_lag = 1

    def next(self):
        # set output to nan if input is nan
        if np.isnan([self.price[0], self.volume[0], self.smooth_range[0]]).any():
            self.l.filter[0] = np.nan
            self.l.upper_band[0] = np.nan
            self.l.lower_band[0] = np.nan
            self.l.regime[0] = np.nan
            return

        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False

        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.filter[0] = self.price[0]
            self.l.upper_band[0] = self.price[0] + self.smooth_range[0]
            self.l.lower_band[0] = self.price[0] - self.smooth_range[0]
            self.l.regime[0] = 0
        else:
            # Calculate volume-based range filter
            if self.volume[0] > self.volume[-1]:
                if self.price[0] - self.smooth_range[0] < self.l.filter[-1]:
                    self.l.filter[0] = self.l.filter[-1]
                else:
                    self.l.filter[0] = self.price[0] - self.smooth_range[0]
            else:
                if self.price[0] + self.smooth_range[0] > self.l.filter[-1]:
                    self.l.filter[0] = self.l.filter[-1]
                else:
                    self.l.filter[0] = self.price[0] + self.smooth_range[0]

            # Calculate upper and lower bands
            self.l.upper_band[0] = self.l.filter[0] + self.smooth_range[0]
            self.l.lower_band[0] = self.l.filter[0] - self.smooth_range[0]

            # Calculate uptrend and downtrend
            if self.l.filter[0] > self.l.filter[-1]:
                self.l.regime[0] = 1
            elif self.l.filter[0] < self.l.filter[-1]:
                self.l.regime[0] = -1
            else:
                self.l.regime[0] = self.l.regime[-1]
