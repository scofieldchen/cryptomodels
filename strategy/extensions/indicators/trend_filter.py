import math

import backtrader as bt
import numpy as np

from .alma import ALMA
from .alpha_trend import AlphaTrend
from .detrend_price import DetrendPriceReversion
from .hma import HMA
from .ladder_supertrend import LadderSupertrend
from .lowpass import LowpassFilter
from .supertrend import SuperTrend


def calculate_ma_by_type(
    prices,
    period: int,
    ma_type: str = "ema",
    alma_offset: float = 0.85,
    alma_sigma: float = 6.0,
    plot: bool = False,
):
    if ma_type == "ema":
        return bt.talib.EMA(prices, timeperiod=period, plot=plot)
    elif ma_type == "hma":
        return HMA(prices, period=period, plot=plot)
    elif ma_type == "alma":
        return ALMA(
            prices, window=period, offset=alma_offset, sigma=alma_sigma, plot=plot
        )
    elif ma_type == "lowpass":
        return LowpassFilter(prices, period=period, plot=plot)
    else:
        raise ValueError("ma_type must be one of 'ema', 'hma', 'alma', 'lowpass'")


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
        * single_ma_type: str, 'ema','hma','alma','lowpass'
        * single_ma_period: int, lookback period for single moving average

        * activate_double_ma: bool, activate double moving average as trend filter, default is EMA
        * double_ma_type: str, 'ema','hma','alma','lowpass'
        * double_ma_fast_period: int, lookback period for fast double moving average
        * double_ma_slow_period: int, lookback period for slow double moving average

        * activate_lst: bool, activate ladder supertrend as trend filter
        * lst_ma_type: str, 'mean','high','low','median'
        * lst_period: int, lookback period for ladder supertrend
        * lst_multiplier: float, volatility multiplier for ladder supertrend

        * activate_supertrend: bool, activate supertrend as trend filter
        * supertrend_period: int, lookback period for supertrend
        * supertrend_multiplier: float, volatility multiplier for supertrend

        * activate_alphatrend: bool, activate alphatrend as trend filter
        * alphatrend_period: int, lookback period for alphatrend
        * alphatrend_multiplier: float, volatility multiplier for alphatrend

        * activate_detrend_price: bool, activate detrend price reversion as trend filter
        * detrend_price_period: int, lookback period for detrend price reversion
        * detrend_price_smooth_period: int, lookback period for smoothing detrend price
        * detrend_price_fisher_period: int, lookback period for Fischer Transform
    """

    lines = ("regime",)
    params = (
        ("activate_single_ma", False),
        ("single_ma_type", "ema"),
        ("single_ma_period", 200),
        ("activate_double_ma", False),
        ("double_ma_type", "ema"),
        ("double_ma_fast_period", 50),
        ("double_ma_slow_period", 200),
        ("activate_lst", False),
        ("lst_ma_type", "mean"),
        ("lst_period", 20),
        ("lst_multiplier", 3.0),
        ("activate_supertrend", False),
        ("supertrend_period", 10),
        ("supertrend_multiplier", 3.0),
        ("activate_alphatrend", False),
        ("alphatrend_period", 14),
        ("alphatrend_multiplier", 3.0),
        ("activate_detrend_price", False),
        ("detrend_price_period", 100),
        ("detrend_price_smooth_period", 100),
        ("detrend_price_fisher_period", 10),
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
            self.single_ma = calculate_ma_by_type(
                self.close, self.p.single_ma_period, self.p.single_ma_type
            )
            self.single_ma_filter = bt.If(self.close > self.single_ma, 1, -1)

        # Double Moving Average(default EMA)
        if self.p.activate_double_ma:
            self.double_ma_fast = calculate_ma_by_type(
                self.close, self.p.double_ma_fast_period, self.p.double_ma_type
            )
            self.double_ma_slow = calculate_ma_by_type(
                self.close, self.p.double_ma_slow_period, self.p.double_ma_type
            )
            self.double_ma_filter = bt.If(
                self.double_ma_fast > self.double_ma_slow, 1, -1
            )

        # Ladder Supertrend
        if self.p.activate_lst:
            self.lst = LadderSupertrend(
                self.open,
                self.high,
                self.low,
                self.close,
                ma_type=self.p.lst_ma_type,
                period=self.p.lst_period,
                multiplier=self.p.lst_multiplier,
                plot=False,
            )
            self.lst_filter = bt.If(self.close > self.lst.lines.supertrend, 1, -1)

        # Supertrend
        if self.p.activate_supertrend:
            self.st = SuperTrend(
                self.high,
                self.low,
                self.close,
                period=self.p.supertrend_period,
                multiplier=self.p.supertrend_multiplier,
                plot=False,
            )
            self.st_filter = bt.If(self.close > self.st.lines.supertrend, 1, -1)

        # Alpha Trend
        if self.p.activate_alphatrend:
            self.at = AlphaTrend(
                self.high,
                self.low,
                self.close,
                period=self.p.alphatrend_period,
                multiplier=self.p.alphatrend_multiplier,
                plot=False,
            )
            self.at_filter = bt.If(self.at.lines.upward_moves > 0, 1, 0)
            self.at_filter = bt.If(self.at.lines.downward_moves > 0, -1, self.at_filter)

        # Detrend Price Reversion
        if self.p.activate_detrend_price:
            self.dpr = DetrendPriceReversion(
                self.close,
                period=self.p.detrend_price_period,
                smooth_period=self.p.detrend_price_smooth_period,
                fisher_period=self.p.detrend_price_fisher_period,
                plot=False,
            )
            self.dpr_filter = self.dpr.lines.regime

    def next(self):
        # Get output of all activated trend filter indicators
        filter_values = []
        if self.p.activate_single_ma:
            filter_values.append(self.single_ma_filter[0])
        if self.p.activate_double_ma:
            filter_values.append(self.double_ma_filter[0])
        if self.p.activate_lst:
            filter_values.append(self.lst_filter[0])
        if self.p.activate_supertrend:
            filter_values.append(self.st_filter[0])
        if self.p.activate_alphatrend:
            filter_values.append(self.at_filter[0])
        if self.p.activate_detrend_price:
            filter_values.append(self.dpr_filter[0])

        # Check if there is nan
        if np.isnan(filter_values).any():
            self.l.regime[0] = np.nan
            return

        # Calculate regime
        # If all activated trend filter indicators are in uptrend then regime is 1
        # If all activated trend filter indicators are in downtrend then regime is -1
        # Else regime is 0
        if filter_values:
            if all(math.isclose(filter_value, 1) for filter_value in filter_values):
                self.l.regime[0] = 1
            elif all(math.isclose(filter_value, -1) for filter_value in filter_values):
                self.l.regime[0] = -1
            else:
                self.l.regime[0] = 0
        else:  # If no trend filter is activated then regime is 0
            self.l.regime[0] = 0
