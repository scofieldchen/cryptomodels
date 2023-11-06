import backtrader as bt
import numpy as np
import math


class BandpassFilter(bt.Indicator):
    """Bandpass filter by john ehlers

    Lines:
        * bandpass: normalized bandpass filter, range from -1 to 1
        * hp: highpass filter, intermediate result
        * bp: bandpass filter, intermediate result
        * peak: peak of the bandpass filter, intermediate result

    Inputs:
        * price: any ndarray/line

    Params:
        * period: int, lookback period
        * bandwidth: float, bandwidth of the filter
    """

    lines = ("bandpass", "hp", "bp", "peak")
    params = (("period", 10), ("bandwidth", 0.3))
    plotinfo = dict(plot=True, subplot=True)

    def __init__(self):
        self.addminperiod(self.p.period)

        # calculate constants
        const = self.p.bandwidth * 2 * math.pi / self.p.period
        gamma = 1.0 / math.cos(const)
        self.beta = math.cos(2 * math.pi / self.p.period)
        self.alpha1 = gamma - math.sqrt((gamma * gamma) - 1)
        self.alpha2 = (math.cos(0.25 * const) + math.sin(0.25 * const) - 1) / math.cos(
            0.25 * const
        )
        self.alpha3 = (math.cos(1.5 * const) + math.sin(1.5 * const) - 1) / math.cos(
            1.5 * const
        )

        # some inputs have leading NAs, set first non-NA bar as first candle
        # calculations start from the first valid bar
        self.first_valid_bar = True
        self.first_valid_bar_index = 0

        # how many lags does recursive operation needs
        self.max_lag = 2

    def next(self):
        # set output to nan if input is nan
        if np.isnan(self.data[0]):
            self.l.bandpass[0] = np.nan
            self.l.hp[0] = np.nan
            self.l.bp[0] = np.nan
            self.l.peak[0] = np.nan
            return

        # calculations start from first non-NA bar
        if self.first_valid_bar:
            self.first_valid_bar_index = len(self)
            self.first_valid_bar = False

        # set initial values first then perform recursive operation
        if len(self) < self.first_valid_bar_index + self.max_lag:
            self.l.bandpass[0] = 0
            self.l.hp[0] = 0
            self.l.bp[0] = 0
            self.l.peak[0] = 0
        else:
            # apply the filter to input
            self.l.hp[0] = (1 + self.alpha2 / 2) * (self.data[0] - self.data[-1]) + (
                1 - self.alpha2
            ) * self.l.hp[-1]
            self.l.bp[0] = (
                0.5 * (1 - self.alpha1) * (self.l.hp[0] - self.l.hp[-2])
                + self.beta * (1 + self.alpha1) * self.l.bp[-1]
                - self.alpha1 * self.l.bp[-2]
            )

            # normalize the output
            self.l.peak[0] = 0.991 * self.l.peak[-1]
            if abs(self.l.bp[0]) > self.l.peak[0]:
                self.l.peak[0] = abs(self.l.bp[0])

            if not math.isclose(self.l.peak[0], 0):
                self.l.bandpass[0] = self.l.bp[0] / self.l.peak[0]
            else:
                self.l.bandpass[0] = 0
