from typing import List

import talib
import pandas as pd


class Indicator:
    """技术指标基类"""
    COLUMNS = ["open", "high", "low", "close"]

    def __init__(self,
                 smooth_period: int = 10,
                 scale_period: int = 365) -> None:
        self.smooth_period = smooth_period
        self.scale_period = scale_period
        self.value = None
        self.score = None
        self.signal = None
    
    def calculate(self, ohlcv: pd.DataFrame) -> pd.Series:
        """要求子类重写"""
        raise NotImplementedError

    def _verify_fields(self, columns: List[str]) -> None:
        """检查输入是否包含ohlcv"""
        for col in Indicator.COLUMNS:
            if col not in columns:
                raise ValueError(f"Input data missing field '{col}'")

    def _verify_lookback(self) -> None:
        """检查样本长度是否足够"""
        pass


class PPO(Indicator):
    def __init__(self,
                 fast_period: int = 12,
                 slow_period: int = 26,
                 smooth_period: int = 10,
                 scale_period: int = 365) -> None:
        super().__init__(smooth_period, scale_period)
        self.fast_period = fast_period
        self.slow_period = slow_period

    def __str__(self):
        return f"PPO({self.fast_period}, {self.slow_period})"
    
    def calculate(self, ohlcv: pd.DataFrame) -> pd.Series:
        self._verify_fields(ohlcv.columns)