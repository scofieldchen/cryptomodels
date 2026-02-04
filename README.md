# CryptoModels: 量化交易研究与策略开发

专注于加密货币市场的**研究导向型**量化项目。本项目旨在通过严谨的统计学方法和工程化手段，探索市场微观结构、因子有效性及自动化交易策略的鲁棒性。

> **研究核心**：数据驱动，逻辑透明，可复现性。

## 🔬 研究模块

### 1. 策略研发中心
探索不同市场机制下的 Alpha 来源：
- **趋势捕捉**: 深入研究时间序列趋势交易，并结合多周期 (MTF) 信号过滤噪音。
- **均值回归**: 基于均值回归理论，量化价格极端偏离后的均值回归概率。
- **动量体系**: 构建跨品种动量评分模型，研究动量在加密货币市场的持续性与衰减特征。
- **鲁棒性验证**: 核心策略均经过步进回测 (Walk-Forward Analysis) 验证，以评估参数在非样本内数据上的稳定性。

### 2. 量化分析与风险建模
对市场环境与策略绩效进行多维度解构：
- **市场环境识别**: 利用统计建模区分趋势、震荡及高波动状态，动态调整策略权重。
- **相关性研究**: 分析主流币与山寨币的动态相关性，优化跨品种对冲策略。
- **风险度量**: 采用夏普比率、索提诺比率及最大回撤等指标，结合风险敞口分析，构建稳健的权益曲线。

### 3. 金融数据工程
为研究提供高质量的底层支撑：
- **高频数据采集**: 基于异步 IO 架构，实现毫秒级 Tick 数据与多周期 OHLCV 数据的自动化清洗与存储。
- **混合存储架构**: 结合本地时序文件与 Google BigQuery 云端仓库，支持 TB 级历史数据的快速回溯。

## 🛠 技术栈

- **核心语言**: Python (Pandas, NumPy, Scipy)
- **回测引擎**: Backtrader (事件驱动), Vectorized Backtesting
- **数据工程**: CCXT, SQLAlchemy, Google BigQuery, PyArrow
- **可视化**: Plotly, Matplotlib, Seaborn
- **分析工具**: Pyfolio, Empyrical, TA-Lib

## 📁 目录结构

```text
cryptomodels/
├── strategy/           # 策略研究 Notebooks (包含实验思路与回测逻辑)
├── analytics/          # 市场分析、绩效评估与风险建模工具
├── data/               # ETL 脚本、数据清洗与交易所 API 接口
├── extensions/         # 自定义指标库与回测引擎扩展模块
└── requirements.txt    # 研究环境依赖
```

## 🧪 研究工作流

本项目的设计初衷是支持完整的量化研究生命周期：

### Step 1: 数据准备
通过内置脚本获取研究样本。例如，获取 Binance 永续合约的历史分钟线：
```bash
python data/get_binance_kline.py --symbol BTCUSDT --interval 1m --type perps
```

### Step 2: 探索性数据分析
进入 `analytics/` 目录，利用 Jupyter Notebook 观察市场特征。例如，通过 `market_breadth.ipynb` 分析市场宽度，或通过 `correlation.ipynb` 观察品种相关性。

### Step 3: 回溯检验/策略开发
在 `strategy/` 目录下进行逻辑实现。
- **快速验证**：使用向量化回测脚本快速验证想法。
- **深度仿真**：运行 `strategy/*.ipynb`，通过 Backtrader 进行事件驱动型回测。

### Step 4: 绩效分析
运行 `analytics/performance.ipynb`，导入回测产生的权益曲线，生成专业的量化分析报告（包含滚动夏普比率、回撤分布等）。
