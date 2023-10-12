import backtrader as bt
import numpy as np


class TrendFilter(bt.Indicator):
    """
    Universal trend filter indicator. The indicator contains 3 values,
    1 for an uptrend, 0 for a neutral trend, -1 for a downtrend

    Lines:
        * regime: 1 for uptrend, 0 for neutral, -1 for downtrend

    Inputs:
        * open: ndarray, usually the open price
        * high: ndarray, usually the high price
        * low: ndarray, usually the low price
        * close: ndarray, usually the close price

    Params:
        * activate_single_ma: bool, activate single moving average as trend filter, default is EMA
        * single_ma_period: int, lookback period for single moving average
        * activate_double_ma: bool, activate double moving average as trend filter, default is EMA
        * double_ma_fast_period: int, lookback period for fast double moving average
        * double_ma_slow_period: int, lookback period for slow double moving average
    """

    lines = ("regime",)
    params = (
        ("activate_single_ma", False),
        ("single_ma_period", 200),
        ("activate_double_ma", False),
        ("double_ma_fast_period", 50),
        ("double_ma_slow_period", 200),
    )
    plotinfo = dict(plot=False)

    def __init__(self):
        # Reference to ohlc
        self.open = self.datas[0]
        self.high = self.datas[1]
        self.low = self.datas[2]
        self.close = self.datas[3]

        # -------------------------- Trend Filter Indicators -------------------------- #
        # Calculate indicator if activated, the output of the indicator should consist of 1, -1, or 0
        # 1 for uptrend, -1 for downtrend, 0 for neutral trend

        # Single Moving Average(default EMA)
        if self.p.activate_single_ma:
            self.single_ma = bt.talib.EMA(
                self.close, timeperiod=self.p.single_ma_period, plot=False
            )
            self.single_ma_filter = bt.If(self.close > self.single_ma, 1, -1)

        # Double Moving Average(default EMA)
        if self.p.activate_double_ma:
            self.double_ma_fast = bt.talib.EMA(
                self.close, timeperiod=self.p.double_ma_fast_period, plot=False
            )
            self.double_ma_slow = bt.talib.EMA(
                self.close, timeperiod=self.p.double_ma_slow_period, plot=False
            )
            self.double_ma_filter = bt.If(
                self.double_ma_fast > self.double_ma_slow, 1, -1
            )

    def next(self):
        # Get output of all activated trend filter indicators
        filter_values = []
        if self.p.activate_single_ma:
            filter_values.append(self.single_ma_filter[0])
        if self.p.activate_double_ma:
            filter_values.append(self.double_ma_filter[0])

        # Check if there is nan
        if np.isnan(filter_values).any():
            self.l.regime[0] = np.nan
            return

        # Calculate regime
        # If all activated trend filter indicators are in uptrend then regime is 1
        # If all activated trend filter indicators are in downtrend then regime is -1
        # Else regime is 0
        if filter_values:
            if all(filter_value == 1 for filter_value in filter_values):
                self.l.regime[0] = 1
            elif all(filter_value == -1 for filter_value in filter_values):
                self.l.regime[0] = -1
            else:
                self.l.regime[0] = 0
        else:  # If no trend filter is activated then regime is 0
            self.l.regime[0] = 0
