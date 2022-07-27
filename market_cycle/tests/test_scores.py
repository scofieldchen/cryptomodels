import numpy as np
import pandas as pd

from scores import indicators
from scores.score import IndicatorScore
from scores.system import ScoreSystem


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
# score = IndicatorScore(indicators.AROONOSC())
# print(score.indicator)
# res = score.calculate(ohlcv)
# print(res.info())
# print(res)
# print(score.score)
# print(score.signal)


# 测试ScoreSystem
system = ScoreSystem()
res = system.calculate(ohlcv)
# print(res.signals)
# print(res.scores)
# print(res.prices)
# axes = res.plot_scores()