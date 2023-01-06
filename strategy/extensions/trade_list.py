import backtrader as bt


class TradeList(bt.Analyzer):
    """
    Custom analyzer to record every trade, must set cerebro.run(tradehistory=True)
    """
    def __init__(self):
        self.trades = []
        
    def notify_trade(self, trade):
        if not trade.isclosed:
            return
        
        side = "long" if trade.history[0].event.size > 0 else "short"
        entry_price = trade.history[len(trade.history)-1].status.price
        exit_price = trade.history[len(trade.history)-1].event.price
        
        size = value = 0.0
        for record in trade.history:
            if abs(size) < abs(record.status.size):
                size = record.status.size
                value = record.status.value

        self.trades.append({
            "ref": trade.ref,
            "ticker": trade.data._name,
            "side": side,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "size": size,
            "value": value,
            "commission": trade.commission,
            "pnl": trade.pnl,
            "netpnl": trade.pnlcomm,
            "entry_date": bt.num2date(trade.dtopen),
            "exit_date": bt.num2date(trade.dtclose),
            "barlen": trade.barlen
        })
    
    def get_analysis(self):
        return self.trades