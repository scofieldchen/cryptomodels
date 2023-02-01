import numpy as np
import pandas as pd


def calc_returns(close: pd.Series,
                 position: pd.Series,
                 method: str = "simple") -> pd.DataFrame:
    """
    calculate strategy returns
    
    Args:
        close (series): timeseries data represents close prices
        position (series): timeseries data represents position status
        method (str): how to calculate return, 'simple' or 'log'
            simple return r(t) = p(t)/p(t-1) - 1
            log return r(t) = log(p(t)/p(t-1))
            for small dataset, two methods yield similar results, for big
            dataset, the differences could be huge
    
    Returns:
        dataframe of daily and cumulative returns
    """
    pos = pd.concat({"close": close, "position": position}, axis=1)
    
    if method == "simple":
        pos["returns"] = pos["close"].pct_change(1)
        pos["strat_returns"] = pos["position"].shift(1) * pos["returns"]
        pos["cum_returns"] = (1 + pos["returns"]).cumprod() - 1
        pos["strat_cum_returns"] = (1 + pos["strat_returns"]).cumprod() - 1
    elif method == "log":
        pos["returns"] = np.log(pos["close"]/pos["close"].shift(1))
        pos["strat_returns"] = pos["position"].shift(1) * pos["returns"]
        pos["cum_returns"] = pos["returns"].cumsum()
        pos["strat_cum_returns"] = pos["strat_returns"].cumsum()
    else:
        raise ValueError("method must be one of (simple, log)")
    
    return pos.fillna(0.0)


def calc_return_stats(rets: pd.Series, annual_factor: int = 365) -> dict:
    """
    calculate stats based on strategy returns
    
    Args:
        rets (series): strategy returns
        annual_factor (int): annualization factor, number of bars in one year
    
    Returns:
        dict of common metrics
    """
    cum_rets = (1 + rets).cumprod() - 1

    # Total return
    total_return = cum_rets[-1]

    # Annualized return
    annual_return = rets.mean() * annual_factor

    # Annualized volatility
    annual_volatility = rets.std() * np.sqrt(annual_factor)

    # Sharpe ratio
    sharpe_ratio = annual_return / annual_volatility

    # Max drawdown
    peak = cum_rets.cummax()
    drawdown = peak - cum_rets
    max_idx = drawdown.argmax()
    max_drawdown = 1 - cum_rets[max_idx]/peak[max_idx]

    return {
        "total_return": total_return,
        "annual_return": annual_return,
        "annual_volatility": annual_volatility,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown
    }


def get_long_trades(data: pd.DataFrame) -> pd.DataFrame:
    """
    Extract long trades from backtested results
    """
    trades = []
    
    for i, (ts, row) in enumerate(data.iterrows()):
        if i == 0:
            continue
        
        prev_pos = data.position[i-1]
        curr_pos = data.position[i]
        
        if prev_pos in [0, -1] and curr_pos == 1:
            side = "long"
            entry_date = ts
            entry_price = row["close"]
        
        if prev_pos == 1 and curr_pos in [0, -1]:
            exit_date = ts
            exit_price = row["close"]
            trades.append({
                "side": side,
                "entry_date": entry_date,
                "entry_price": entry_price,
                "exit_date": exit_date,
                "exit_price": exit_price
            })
    
    return pd.DataFrame(trades)


def get_short_trades(data: pd.DataFrame) -> pd.DataFrame:
    """
    Extract short trades from backtested results
    """
    trades = []
    
    for i, (ts, row) in enumerate(data.iterrows()):
        if i == 0:
            continue
        
        prev_pos = data.position[i-1]
        curr_pos = data.position[i]
        
        if prev_pos in [0, 1] and curr_pos == -1:
            side = "short"
            entry_date = ts
            entry_price = row["close"]
        
        if prev_pos == -1 and curr_pos in [0, 1]:
            exit_date = ts
            exit_price = row["close"]
            trades.append({
                "side": side,
                "entry_date": entry_date,
                "entry_price": entry_price,
                "exit_date": exit_date,
                "exit_price": exit_price
            })
    
    return pd.DataFrame(trades)


def calc_trade_stats(close: pd.Series, position: pd.Series) -> dict:
    """
    calculate stats based on closed trades
    
    Args:
        close (series): timeseries data represents close prices
        position (series): timeseries data represents position status
    
    Returns:
        dict of trade stats
    """
    data = pd.concat({"close": close, "position": position}, axis=1)
    
    # set position[0] to 0, make sure at have least one trade
    data.iloc[0, 1] = 0
    
    long_trades = get_long_trades(data)
    short_trades = get_short_trades(data)
    long_trades["pnl"] = long_trades["exit_price"]/long_trades["entry_price"] - 1
    short_trades["pnl"] = short_trades["entry_price"]/short_trades["exit_price"] - 1
    trades = pd.concat([long_trades, short_trades], ignore_index=True)
    
    total_trades = len(trades)
    win_trades = len(trades.query("pnl > 0"))
    win_rate = win_trades / total_trades
    avg_win = trades.query("pnl > 0")["pnl"].mean()
    avg_loss = trades.query("pnl < 0")["pnl"].mean()
    
    try:
        avg_win_loss_ratio = abs(avg_win/avg_loss)
    except ZeroDivisionError:
        avg_win_loss_ratio = 0
    
    return {
        "total_trades": total_trades,
        "win_rate": win_rate,
        "avg_win_loss_ratio": avg_win_loss_ratio
    }


def calc_stats(rets: pd.Series,
               close: pd.Series,
               position: pd.Series,
               annual_factor: int = 365) -> dict:
    """
    calculate return stats and trade stats
    
    Args:
        rets (series): strategy returns
        close (series): timeseries data represents close prices
        position (series): timeseries data represents position status
        annual_factor (int): annualization factor, number of bars in one year
    
    Returns:
        dict of stats
    """
    return_stats = calc_return_stats(rets, annual_factor)
    trade_stats = calc_trade_stats(close, position)
    return_stats.update(trade_stats)
    return return_stats
