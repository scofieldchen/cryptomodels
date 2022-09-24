from abc import ABC, abstractmethod

import talib
from pandas import DataFrame, Series


class Indicator(ABC):
    @property
    @abstractmethod
    def max_lookback(self):
        pass

    @abstractmethod
    def calculate(self, ohlcv: DataFrame) -> Series:
        pass


class PPO(Indicator):
    def __init__(self, fast_period: int = 12, slow_period: int = 26) -> None:
        self.fast_period = fast_period
        self.slow_period = slow_period

    def __str__(self) -> str:
        return f"PPO({self.fast_period},{self.slow_period})"

    @property
    def max_lookback(self) -> int:
        return max(self.fast_period, self.slow_period)

    def calculate(self, ohlcv: DataFrame) -> Series:
        fast_ma = talib.EMA(ohlcv["close"], timeperiod=self.fast_period)
        slow_ma = talib.EMA(ohlcv["close"], timeperiod=self.slow_period)
        return (fast_ma / slow_ma - 1) * 100


class Stoch(Indicator):
    def __init__(self,
                 fastk_period: int = 14,
                 slowk_period: int = 3,
                 slowd_period: int = 3) -> None:
        self.fastk_period = fastk_period
        self.slowk_period = slowk_period
        self.slowd_period = slowd_period

    def __str__(self) -> str:
        return f"Stochastic({self.fastk_period},{self.slowk_period},{self.slowd_period})"

    @property
    def max_lookback(self) -> int:
        return max(self.fastk_period, self.slowk_period, self.slowd_period)
    
    def calculate(self, ohlcv: DataFrame) -> Series:
        _, slowd = talib.STOCH(ohlcv["high"], ohlcv["low"], ohlcv["close"],
                               fastk_period=self.fastk_period,
                               slowk_period=self.slowk_period,
                               slowd_period=self.slowd_period)
        return slowd


class RSI(Indicator):
    def __init__(self, period: int = 14) -> None:
        self.period = period

    def __str__(self) -> str:
        return f"RSI({self.period})"

    @property
    def max_lookback(self) -> int:
        return self.period

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.RSI(ohlcv["close"], timeperiod=self.period)


class CCI(Indicator):
    def __init__(self, period: int = 20) -> None:
        self.period = period

    def __str__(self) -> str:
        return f"CCI({self.period})"

    @property
    def max_lookback(self) -> int:
        return self.period

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.CCI(ohlcv["high"], ohlcv["low"], ohlcv["close"], timeperiod=self.period)


class CMO(Indicator):
    def __init__(self, period: int = 20) -> None:
        self.period = period

    def __str__(self) -> str:
        return f"CMO({self.period})"

    @property
    def max_lookback(self) -> int:
        return self.period

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.CMO(ohlcv["close"], timeperiod=self.period)


class ULTOSC(Indicator):
    def __init__(self,
                 fast_period: int = 7,
                 mid_period: int = 14,
                 slow_period: int = 28) -> None:
        self.fast_period = fast_period
        self.mid_period = mid_period
        self.slow_period = slow_period

    def __str__(self) -> str:
        return f"ULTOSC({self.fast_period},{self.mid_period},{self.slow_period})"

    @property
    def max_lookback(self) -> int:
        return max(self.fast_period, self.mid_period, self.slow_period)

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.ULTOSC(ohlcv["high"], ohlcv["low"], ohlcv["close"],
                            self.fast_period, self.mid_period, self.slow_period)


class WILLR(Indicator):
    def __init__(self, period: int = 20) -> None:
        self.period = period

    def __str__(self) -> str:
        return f"WILLR({self.period})"

    @property
    def max_lookback(self) -> int:
        return self.period

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.WILLR(ohlcv["high"], ohlcv["low"], ohlcv["close"], timeperiod=self.period)


class AROONOSC(Indicator):
    def __init__(self, period: int = 20) -> None:
        self.period = period

    def __str__(self) -> str:
        return f"AROONOSC({self.period})"

    @property
    def max_lookback(self) -> int:
        return self.period

    def calculate(self, ohlcv: DataFrame) -> Series:
        return talib.AROONOSC(ohlcv["high"], ohlcv["low"], timeperiod=self.period)
