import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objs as go
import seaborn as sns
from matplotlib.ticker import PercentFormatter


def log(text: str, verbose: bool) -> None:
    if verbose:
        print(text)


def style_stats_table(stats_table: pd.DataFrame):
    return (
        stats_table.style.format(precision=2)
        .format(
            "{:.1%}",
            subset=["total_return", "cagr", "max_drawdown", "avg_drawdown", "win_rate"],
        )
        .bar(
            subset=[
                "total_return",
                "sharpe",
                "win_rate",
                "profit_factor",
                "pessimistic_return_ratio",
            ],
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


def plot_train_test_equity_curve(
    train_equity_curve: pd.Series,
    test_equity_curve: pd.Series,
    width: int = 1000,
    height: int = 618,
):
    fig = go.Figure()

    # Plot equity curve from training set
    fig.add_scatter(
        x=train_equity_curve.index,
        y=train_equity_curve,
        name="Train",
        line=dict(color="blue"),
    )

    # Plot equity curve from testing set
    fig.add_scatter(
        x=test_equity_curve.index,
        y=test_equity_curve,
        name="Test",
        line=dict(color="red"),
    )

    # Add gray background for test set
    test_start_date = test_equity_curve.index[0]
    test_end_date = test_equity_curve.index[-1]
    fig.add_vrect(
        x0=test_start_date,
        x1=test_end_date,
        fillcolor="LightSalmon",
        opacity=0.3,
        layer="below",
        line_width=0,
    )

    fig.update_layout(width=width, height=height, title="Equity Curve")
    fig.show()
