# Investment Research Agent

一个以 A股为优先市场的中长期投资研究 Agent，用来辅助财报、消息面、行情和风险分析。

项目已经跑通第一条规则版 A股单股票研究链路，并完成了第一版 LLM 兼容适配层。
当前策略是用确定性 tools 提供事实底座，用 DeepSeek 作为近期主力 LLM 大脑，把结构化研究结果转成更自然的交互式回答。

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

如果要接入 DeepSeek 或其他 OpenAI-compatible LLM：

```bash
export RE_AGENT_LLM_PROVIDER="deepseek"
export RE_AGENT_LLM_BASE_URL="https://api.deepseek.com/v1"
export RE_AGENT_LLM_API_KEY="<your-api-key>"
export RE_AGENT_LLM_MODEL="deepseek-chat"
```

LLM API key 只放在本地环境变量或 `.env` 中，不提交到仓库。

## 当前进度

已完成：

- FastAPI 后端基础结构。
- A股 symbol 归一化。
- `AkShareProvider`：公司信息、财务分析指标、三表、日线行情。
- `JsonFileCache`：缓存 AkShare 原始 records。
- `QuantMysqlMarketDataProvider`：读取 quant 项目已有 MySQL 行情库。
- `tools/financials.py`：提取三表核心指标，计算同比、环比、趋势，生成 Agent 可消费的财报摘要。
- `FundamentalAgent`：规则版基本面分析，输出 `rating`、`confidence`、`thesis`、`findings`、`open_questions`。
- `ResearchOrchestrator`：动态研究循环骨架，维护 `ResearchContext` 和 `ResearchPlan`。
- `ResearchService` 和 `POST /research/single-symbol` API。
- `llm/` 统一 LLM 适配层，支持 Fake LLM 和 OpenAI-compatible chat completions。
- `ResearchSynthesisAgent`：把规则版研究结果归纳成自然语言结论。
- `POST /llm/complete`：本地调试用的通用 LLM 补全接口。
- `ChatUnderstandingAgent`：通用 chat 的意图和实体分诊层，负责判断是否进入研究能力。
- `tools/market_data.py`：读取真实日 K，并生成区间表现、均线、成交量、波动率、最大回撤等行情摘要。
- `tools/symbol_search.py`：股票候选搜索工具，当前 Provider 通过 `quant /api/stocks/search` 召回候选。
- `POST /chat`：第一版聊天入口，接收用户原话和最近消息，由 `re_agent` 判断闲聊、股票研究或澄清需求。

当前测试：

```bash
python -m pytest
```

当前链路：

```text
API -> ResearchService -> SingleSymbolResearchWorkflow -> ResearchOrchestrator
  -> FundamentalAgent -> financial tools -> AkShareProvider
  -> optional ResearchSynthesisAgent -> DeepSeek/OpenAI-compatible LLM
```

## 本地启动

`8000` 端口通常留给 quant Web，本项目可以用 `8010`：

```bash
.venv/bin/uvicorn re_agent.api.main:app --host 127.0.0.1 --port 8010
```

健康检查：

```bash
curl http://127.0.0.1:8010/health
```

单股票研究接口：

```bash
curl -X POST http://127.0.0.1:8010/research/single-symbol \
  -H "Content-Type: application/json" \
  -d '{"symbol":"600519","objective":"判断贵州茅台是否值得进入长期观察池"}'
```

返回里前端可以先展示：

- `rating`
- `confidence`
- `thesis`
- `findings`
- `open_questions`
- `synthesis`

LLM 调试接口：

```bash
curl -X POST http://127.0.0.1:8010/llm/complete \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"用一句话说明你已接入。"}]}'
```

聊天入口：

```bash
curl -X POST http://127.0.0.1:8010/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"local-demo","message":"我觉得山西汾酒这只票不太行，你帮我看看？","messages":[],"context":{"source":"quant","market":"CN"}}'
```

`/chat` 会先通过 `ChatUnderstandingAgent` 做结构化理解：判断能力域和 intent，并从自然语言中抽取股票名称片段。
如果需要确认股票，`re_agent` 会通过 `tools/symbol_search.py` 调用股票候选 Provider；默认 Provider 连接 `quant` 的股票搜索接口，配置为 `RE_AGENT_QUANT_BASE_URL=http://127.0.0.1:8000`、`RE_AGENT_QUANT_STOCK_SEARCH_PATH=/api/stocks/search`。
LLM 不直接决定股票代码；最终 symbol 必须来自股票搜索结果。遇到多候选时会返回 `status=needs_clarification` 和 `clarification.options`。
当 intent 被标准化为 `single_stock_research` 且股票已确认时，`ChatService` 会进入 `ResearchService`，由既有单股研究 workflow 执行研究；普通闲聊不会进入 workflow。

## 数据 Provider 示例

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

如果要优先读取 `quant` MySQL 中的日 K：

```python
from re_agent.data.providers.quant_mysql_provider import QuantMysqlMarketDataProvider
from re_agent.tools.market_data import build_daily_k_summary

provider = QuantMysqlMarketDataProvider(database_url="mysql+pymysql://root:<password>@127.0.0.1:3306/quant?charset=utf8mb4")
summary = build_daily_k_summary(provider, "600519", periods=60, adjust="qfq")
```

`build_daily_k_summary` 会输出适合 Agent/LLM 消费的结构化行情摘要，包括最新交易日、区间涨跌幅、均线、成交量/成交额、波动率、最大回撤和最近若干根日 K。
其中 `data_quality` 是工具层生成的数据可用性提示，会区分成交量/成交额的 `NULL` 和 `0`，并提示交易日间隔较大的情况。

本地已用 `quant` MySQL 验证 `600519` 的日 K 摘要链路可以跑通。注意 `QUANT_MYSQL_URL` 属于本地 `.env` 配置，不提交到仓库。

## 架构

见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 下一步方向

接下来优先把 LLM 和 tools 结合起来，让模型的回答建立在可追踪的数据结果上。

近期主线：

- LLM：DeepSeek 作为当前主力大脑；保留 OpenAI-compatible 适配层，方便之后切换其他模型。
- 聊天入口：让调用方传用户原话和页面上下文，由 `re_agent` 判断是否触发股票研究、行情查询、财报分析或新闻检索。
- 行情 tools：第一版日 K 摘要工具已完成；下一步把它接入聊天式研究入口，让 LLM 必须通过 tool 获取真实 OHLCV、复权价格、均线和区间统计。
- 基本面 tools：把当前 AkShare/Tushare 原型沉淀成稳定的财报数据层，覆盖三表、核心财务指标、同比/环比、利润质量、偿债和现金流检查。
- 新闻/公告 tools：公告和财报原文优先走巨潮等官方披露源；新闻先做轻量聚合与缓存，再考虑爬虫。爬虫只作为缺失数据兜底，不作为事实层唯一来源。

保留当前确定性工具和规则版 Agent 作为事实底座。LLM 先负责表达、追问、解释和总结，不直接编造数据。

当前未完成事项：

- 把日 K 行情 tool 接入聊天式研究入口，让 LLM 在回答价格、走势、均线和波动率问题时必须先取真实数据。
- 梳理 `quant` MySQL 多数据源同日记录的优先级和去重策略，避免同一交易日重复进入统计窗口。
- 继续建设基本面 tool，补齐更稳定的三表、核心指标、公告原文和财报事实引用。

## 与 quant 的协作边界

`quant` 负责用户工作台：Web 聊天框、`session_id`、消息历史、页面上下文、会话列表和用户可见审计。
`re_agent` 负责研究智能：意图识别、研究规划、tool 调用、回答生成，以及从会话中提炼可复用的 agent memory。

对话原文和上下文快照应由 `quant` 作为主记录保存；`re_agent` 的 memory 不是聊天记录备份，而是经过策略筛选后的长期偏好、研究假设、风险关注点和事实摘要。
未来聊天接口应让 `quant` 传入用户原话、最近消息和页面上下文，由 `re_agent` 返回回答、意图、引用、tool 调用摘要和可选的 memory 更新提示。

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
