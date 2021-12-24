import pandas as pd

import indicators
from score import IndicatorScore


class ScoreSystem:
    """管理员类，提供计算指标和评分的接口"""
    def __init__(self) -> None:
        self.indicators = [
            indicators.PPO(12, 26),
            indicators.Stoch(14, 3, 3),
            indicators.RSI(14),
            indicators.CCI(20),
            indicators.CMO(20),
            indicators.ULTOSC(7, 14, 28),
            indicators.WILLR(20),
            indicators.AROONOSC(20)
        ]
        self.score_machine = IndicatorScore(smooth_period=10, scale_period=365)

    def calculate(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        scores = {}
        for indicator in self.indicators:
            self.score_machine.indicator = indicator
            values = self.score_machine.calculate(ohlcv)
            scores[str(indicator)] = values["scaled"]
        scores_df = pd.DataFrame(scores)
        scores_df["mean"] = scores_df.mean(axis=1)
        return scores_df
        