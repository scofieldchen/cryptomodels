import backtrader as bt


class IntradayHourFilter(bt.Indicator):
    """
    Restricting strategies to trade only in specific time frames

    Lines:
        * session: 1 for trading session, 0 for non-trading session

    Inputs:
        * data: data feed

    Params:
        * start_hour: int, start hour of trading session
        * hours: int, number of hours for trading session
    """

    lines = ("session",)
    params = (
        ("start_hour", 0),
        ("hours", 8),
    )
    plotinfo = dict(plot=False)

    def __init__(self):
        # Determine end hour, if end hour is greater than 24, set to 24
        self.end_hour = min(self.p.start_hour + self.p.hours, 24)

    def next(self):
        # If current hour is within trading session, set session to 1, otherwise 0
        if self.p.start_hour <= self.data.datetime.time().hour < self.end_hour:
            self.lines.session[0] = 1
        else:
            self.lines.session[0] = 0
