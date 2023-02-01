import talib
import numpy as np
import pandas as pd


def supertrend(high: pd.Series,
               low: pd.Series,
               close: pd.Series,
               period: int = 10,
               multiplier: float = 3.0) -> pd.DataFrame:
    # calculate ATR
    atr = talib.ATR(high, low, close, timeperiod=period)

    # final upperband and lowerband
    hl2 = (high + low) / 2
    final_upperband = hl2 + multiplier * atr
    final_lowerband = hl2 - multiplier * atr

    # initialize supertrend
    # if True, uptrend, if False, downtrend
    supertrend = np.full(len(close), True, dtype=bool)

    for i in range(1, len(close)):
        curr, prev = i, i-1

        # if current price cross above upperband, uptrend begins
        if close[curr] > final_upperband[prev]:
            supertrend[curr] = True
        # if current price cross below lowerband, dntrend begins
        elif close[curr] < final_lowerband[prev]:
            supertrend[curr] = False
        # price move in the same direction, trend continues
        else:
            supertrend[curr] = supertrend[prev]

            # adjustment to the final bands
            if supertrend[curr] and final_lowerband[curr] < final_lowerband[prev]:
                final_lowerband[curr] = final_lowerband[prev]
            if not supertrend[curr] and final_upperband[curr] > final_upperband[prev]:
                final_upperband[curr] = final_upperband[prev]

        # remove bands depending on the trend direction for visualization
        if supertrend[curr]:
            final_upperband[curr] = np.nan
        else:
            final_lowerband[curr] = np.nan

    # combine results
    res = pd.DataFrame({
        "supertrend": supertrend,
        "final_lowerband": final_lowerband,
        "final_upperband": final_upperband
    }, index=close.index)
    
    return res