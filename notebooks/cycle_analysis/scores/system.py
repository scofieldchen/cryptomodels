from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from scores import indicators
from scores.score import IndicatorScore


@dataclass(repr=False)
class ScoreResults:
    signals: Dict[str, str]
    scores: pd.Series
    prices: pd.Series

    def plot_scores(self, figsize: Optional[Tuple] = None) -> Any:
        if not figsize:
            figsize = (10, 8)
        
        fig, (ax0, ax1) = plt.subplots(
            nrows=2, ncols=1, figsize=figsize, sharex=True)
        ax0 = sns.lineplot(x=self.prices.index, y=self.prices, ax=ax0)
        ax0.set(title="Daily Price", xlabel="", ylabel="")
        ax1 = sns.lineplot(x=self.scores.index, y=self.scores, ax=ax1)
        ax1.set(title="Indicator Score", xlabel="", ylabel="")
        
        plt.tight_layout()
        return ax0, ax1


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

    def calculate(self, ohlcv: pd.DataFrame) -> ScoreResults:
        scores, signals = {}, {}
        for indicator in self.indicators:
            self.score_machine.indicator = indicator
            scores[str(indicator)] = self.score_machine.calculate(ohlcv)
            signals[str(indicator)] = self.score_machine.signal
        mean_scores = pd.DataFrame(scores).mean(axis=1)
        return ScoreResults(signals, mean_scores, ohlcv["close"])
        