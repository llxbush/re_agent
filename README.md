# Investment Research Agent

一个以 A股为优先市场的中长期投资研究 Agent，用来辅助财报、消息面、行情和风险分析。

项目会从数据层开始，逐步扩展到工具层、工作流和 Agent 编排。

## 环境准备

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

A股数据源依赖：

```bash
python -m pip install -e ".[cn-data,dev]"
```

如果要读取 `quant` 项目的 MySQL 行情库：

```bash
python -m pip install -e ".[mysql,dev]"
export QUANT_MYSQL_URL="mysql+pymysql://root:<password>@127.0.0.1:3306/quant?charset=utf8mb4"
```

## 当前开发切片

第一条可用链路是 A股数据 Provider：

```python
from datetime import date

from re_agent.data.models import StatementType
from re_agent.data.providers.akshare_provider import AkShareProvider

provider = AkShareProvider()
company = provider.get_company("600519")
metrics = provider.get_financial_metrics("600519")
income_metrics = provider.get_statement_metrics("600519", StatementType.INCOME)
prices = provider.get_price_history("600519", start_date=date(2024, 1, 1), adjust="qfq")
```

`AkShareProvider` 会把 AkShare 的输出归一化为项目内部模型，后续工具和 Agent 不直接依赖 AkShare 的字段名。

目前财务数据分两类：

- `get_financial_metrics`：财务分析指标，例如毛利率、ROE、每股收益等。
- `get_statement_metrics`：三大财报数据，支持利润表、资产负债表、现金流量表。

如果需要缓存 AkShare 原始响应：

```python
from pathlib import Path

from re_agent.storage.cache import JsonFileCache

provider = AkShareProvider(cache=JsonFileCache(Path(".data/cache")))
```

## 架构

见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 数据源策略

- A股是第一优先市场。
- 财报和公告的事实来源优先使用官方披露文档。
- 结构化财务数据优先使用稳定的数据 Provider。
- 爬虫只作为原始文档或缺失字段的兜底方案。
- 所有外部数据源的字段差异都封装在 adapter 内，Agent 层只看归一化模型。
- 已有 `quant` 项目的 MySQL 行情库可作为日线行情和技术指标的优先读库。
- 本项目的 `.data/cache` 主要缓存新增 AkShare 原始响应、财务指标、公告和新闻原文。

计划支持的数据源：

- A股：有 token 时用 Tushare 获取结构化财报；用 AkShare 快速原型；用巨潮资讯获取公告和年报原文。
- 港股：后续接入 HKEX 披露和行情数据源。
- 美股：保留 SEC EDGAR JSON API 作为扩展 Provider。

## SEC User Agent

请求 SEC 数据时需要设置有辨识度的 user agent：

```bash
export RE_AGENT_SEC_USER_AGENT="your-name your-email@example.com"
```
