import zoneinfo
from dateutil.parser import parse

import funding_rate

start_date = "2021-09-16"
end_date = "2022-09-18"

ticker = "BTC-PERP"
start_date = parse(start_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))
end_date = parse(end_date).replace(tzinfo=zoneinfo.ZoneInfo("UTC"))

# reader = funding_rate.BinanceReader()
reader = funding_rate.FtxReader()
res = reader.read_history(ticker, start_date, end_date)
print(res.head())
print(res.tail())