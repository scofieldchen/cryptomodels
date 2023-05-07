import backtrader as bt


class CryptoCandleM15(bt.feeds.GenericCSVData):
    params = (
        ("datetime", 0),
        ("time", -1),
        ("open", 1),
        ("high", 2),
        ("low", 3),
        ("close", 4),
        ("volume", 5),
        ("openinterest", -1),
        ("dtformat", "%Y-%m-%d %H:%M:%S"),
        ("timeframe", bt.TimeFrame.Minutes),
        ("compression", 15)
    )
    
    
class CryptoCandleH1(bt.feeds.GenericCSVData):
    params = (
        ("datetime", 0),
        ("time", -1),
        ("open", 1),
        ("high", 2),
        ("low", 3),
        ("close", 4),
        ("volume", 5),
        ("openinterest", -1),
        ("dtformat", "%Y-%m-%d %H:%M:%S"),
        ("timeframe", bt.TimeFrame.Minutes),
        ("compression", 60)
    )
    
    
class CryptoCandleH4(bt.feeds.GenericCSVData):
    params = (
        ("datetime", 0),
        ("time", -1),
        ("open", 1),
        ("high", 2),
        ("low", 3),
        ("close", 4),
        ("volume", 5),
        ("openinterest", -1),
        ("dtformat", "%Y-%m-%d %H:%M:%S"),
        ("timeframe", bt.TimeFrame.Minutes),
        ("compression", 240)
    )