from typing import Any, Dict

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.ticker import PercentFormatter


def dict_to_str(d: Dict[str, Any]) -> str:
    """Convert a dictionary to a string representation."""
    key_value_list = [k + "=" + str(v) for k, v in d.items()]
    return ",".join(key_value_list)


def style_stats_table(stats_table: pd.DataFrame):
    return (
        stats_table.style.format(precision=2)
        .format("{:.1%}", subset=["total_return", "cagr", "max_drawdown", "avg_drawdown", "win_rate"])
        .bar(
            subset=["total_return", "sharpe", "win_rate", "profit_factor", "pessimistic_return_ratio"],
            axis=0,
            cmap="viridis",
            width=80,
            height=80,
        )
    )


def plot_stats_table(stats_table: pd.DataFrame, param_name: str):
    fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(8, 7))
    axes = axes.flatten()

    columns = ["total_return", "sharpe", "profit_factor", "win_rate"]

    for col, ax in zip(columns, axes):
        sns.lineplot(stats_table, x=param_name, y=col, ax=ax, marker="o")
        ax.set(title=col, xlabel="", ylabel="")
        if col in ["total_return", "win_rate"]:
            ax.yaxis.set_major_formatter(PercentFormatter(xmax=1.0, decimals=0))

    plt.tight_layout()

    return fig
