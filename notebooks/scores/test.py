import numpy as np
import pandas as pd

import indicators
from score import IndicatorScore


# 生成测试数据
np.random.seed(123)
periods = 500
ohlcv = pd.DataFrame(np.random.randn(periods, 4),
                     index=pd.date_range("2010-01-01", periods=periods),
                     columns=["open", "high", "low", "close"])


# 测试指标
# indicator = indicators.PPO()
# indicator = indicators.Stoch()
# print(indicator)
# res = indicator.calculate(ohlcv)
# print(res)


# 测试IndicatorScore
score = IndicatorScore(indicators.Stoch())
print(score)
res = score.calculate(ohlcv)
print(res.info())
print(res)
print(score.score)
print(score.signal)