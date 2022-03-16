## 统一字段

收益聚合器的vaults数据应包含以下字段，若没有则忽略。

* chain - 区块链名称，统一
* lp - LP名称，无需统一
* farm - 农场名称，无需统一
* reward_apr - 平台奖励APR
* fee_apr - 交易费用APR
* total_apr - 总APR，等于reward_apr + fee_apr
* daily_apr - 日APR，等于total_apr / 365
* total_apy - 总APY
* farm_tvl - 源农场LP的TVL，单位是美元
* vault_tvl - 收益聚合器vault的TVL，单位是美元

## 区块链名称

* ethereum
* bsc
* cronos
* polygon
* heco
* avalanche
* fantom
* moonriver
* okex
* celo
* harmony
* xdai
* boba
* velas
* terra
* solana
* arbitrum
* aurora
* celo
* fuse
* metis
* moonbeam
* optimism

## 收益聚合器名称

* autofarm
* beefy
* pickle
* reaper
* spectrum