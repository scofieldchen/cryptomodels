import math
from typing import Optional, List

import numpy as np
import pandas as pd

from indicators import Indicator


def supersmoother(series: pd.Series, period: int = 10) -> pd.Series:
    a = math.exp(-1.414 * 3.14159 / period)
    b = 2 * a * math.cos(1.414 * 180 / period)
    c2 = b
    c3 = -a * a
    c1 = 1 - c2 - c3
    
    series = series.dropna()
    out = np.zeros(len(series))
    for i in range(2, len(out)):
        out[i] = c1 * (series[i] + series[i-1]) / 2 + c2 * out[i-1] + c3 * out[i-2]
    out[:2] = np.nan
    
    return pd.Series(out, index=series.index)


def scale(series: pd.Series, period: int = 100) -> pd.Series:
    rolling_min = series.rolling(period).min()
    rolling_max = series.rolling(period).max()
    return (series - rolling_min) / (rolling_max - rolling_min) * 100


class IndicatorScore:
    """使用不同指标，使用统一算法进行评分"""
    COLUMNS = ["open", "high", "low", "close"]

    def __init__(self,
                 indicator: Optional[Indicator] = None,
                 smooth_period: int = 10,
                 scale_period: int = 365) -> None:
        self._indicator = indicator
        self.smooth_period = smooth_period
        self.scale_period = scale_period
        self.score = None
        self.signal = None

    def __str__(self) -> str:
        return str(self._indicator)

    @property
    def indicator(self) -> Indicator:
        return self._indicator

    @indicator.setter
    def indicator(self, indicator: Indicator) -> None:
        self._indicator = indicator
    
    def calculate(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        self._verify_fields(ohlcv.columns)
        self._verify_lookback(len(ohlcv))

        values = self._indicator.calculate(ohlcv)
        smooth_values = supersmoother(values, self.smooth_period)
        scaled_values = scale(smooth_values, self.scale_period)
        joined = pd.concat([values, smooth_values, scaled_values], axis=1)
        joined.columns = ["indicator", "smooth", "scaled"]

        self._analyze(scaled_values.iloc[-1])

        return joined

    def _verify_fields(self, columns: List[str]) -> None:
        """检查输入是否包含ohlcv"""
        for col in IndicatorScore.COLUMNS:
            if col not in columns:
                raise ValueError(f"Input ohlcv missing field '{col}'")

    def _verify_lookback(self, sample_size: int) -> None:
        """检查样本长度是否足够"""
        max_lookback = self._indicator.max_lookback + self.smooth_period + self.scale_period
        if sample_size < max_lookback:
            raise Exception(f"Sample size({sample_size}) less than max lookback({max_lookback})")

    def _analyze(self, score: float) -> None:
        self.score = score
        if score <= 10:
            self.signal = "extreme oversold"
        elif score > 10 and score <= 40:
            self.signal = "oversold"
        elif score > 40 and score <= 60:
            self.signal = "neutral"
        elif score > 60 and score <= 90:
            self.signal = "overbought"
        else:
            self.signal = "extreme overbought"