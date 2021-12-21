import numpy as np
import pandas as pd

from indicators import PPO


# 生成测试数据
np.random.seed(123)
periods = 100
ohlcv = pd.DataFrame(np.random.randn(periods, 4),
                     index=pd.date_range("2010-01-01", periods=periods),
                     columns=["open", "high", "low", "kkk"])
# print(ohlcv)


indi = PPO()
print(indi)
indi.calculate(ohlcv)
