# 后端架构

后端按分层架构设计。Agent 应该调用稳定的内部工具，而不是直接依赖某个外部数据源的 API。
LLM 当前以 DeepSeek 为主力大脑，但通过 OpenAI-compatible 适配层接入，方便后续切换或并用其他模型。

## 目标结构

```mermaid
flowchart TD
    UI["Web / CLI"] --> API["api<br/>FastAPI 路由"]
    API --> SVC["services<br/>业务用例编排"]
    SVC --> WF["workflows<br/>研究流程编排"]
    WF --> AG["agents<br/>财报/消息/技术/风险"]
    AG --> LLM["llm<br/>DeepSeek / OpenAI-compatible"]
    AG --> TOOLS["tools<br/>Agent 可调用工具"]
    TOOLS --> DATA["data<br/>数据源适配与归一化"]
    SVC --> STORE["storage<br/>仓储与持久化"]
    DATA --> EXT["外部数据源<br/>Tushare / AkShare / CNINFO / HKEX / SEC"]
    DATA --> QMYSQL["quant MySQL<br/>已有行情与均线"]
    STORE --> CACHE[".data/cache<br/>原始响应缓存"]
    STORE --> DB["Postgres / SQLite"]
```

## 包结构

```text
src/re_agent/
  api/          FastAPI 应用、路由和依赖注入
  agents/       LLM Agent 定义和提示词
  core/         配置、日志和通用错误
  data/         数据源适配器和归一化市场模型
  services/     研究报告生成等应用服务
  storage/      数据库模型和仓储接口
  tools/        暴露给 Agent 的确定性工具
  workflows/    多步骤研究流程编排
```

## Workflow 设计

`workflows` 不是固定的“财务 -> 技术 -> 新闻 -> 风险”流水线，而是研究任务的动态编排层。

单股票研究入口 `single_symbol_research.py` 只负责定义用例边界，例如股票代码、研究目标和研究范围。
真正的执行过程交给 `ResearchOrchestrator`：

```text
ResearchContext     结构化研究状态和可压缩上下文池
ResearchPlan        动态任务队列和任务状态
ResearchOrchestrator
  plan -> act -> observe -> replan -> synthesize
```

早期版本先使用规则版 Planner / Executor，保证行为可测试、可复现。
后续可以把 Planner 或 Synthesizer 替换为 LLM，但数据获取、财务计算和基础分析仍通过确定性 tools / specialist agents 完成。

当前已完成第一版 LLM synthesize 切片：规则版 workflow 先生成 `ResearchResult`，再由 `ResearchSynthesisAgent` 调用 LLM 生成自然语言结论。没有配置 LLM 时，系统仍回退到规则版输出。

## 数据层方向

项目以 A股为优先市场。

- `TushareProvider`：如果有 token，优先用于结构化财报数据。
- `AkShareProvider`：适合快速本地原型和公开数据探索。
- `QuantMysqlMarketDataProvider`：读取 `quant` 项目已入库的日线行情。
- `CninfoProvider`：用于获取官方披露页面中的公告和报告原文。
- `SecEdgarProvider`：保留给未来美股扩展。

所有 Provider 输出都必须先归一化为内部 dataclass，Agent 不能直接消费外部数据源的原始结构。

## 缓存与已有数据

行情数据优先复用 `quant` 项目的 MySQL：

- `instruments`：股票基础信息。
- `daily_bars`：日线 OHLCV。
- `daily_bar_indicators`：已有均线指标。

本项目自己的文件缓存放在 `.data/cache`，主要用于：

- AkShare 原始 records。
- 财务指标原始响应。
- 后续公告、新闻、研报等文本源。

这个分工可以避免重复下载大规模行情，同时保留本项目调试 Agent 所需的可复现原始响应。

## Tool 建设方向

LLM 只负责规划、解释、归纳和追问，涉及价格、财务、公告和新闻事实时必须通过 tool 获取。

优先级：

1. 日 K 行情 tool：读取 `quant` MySQL 中已经同步好的完整日线数据，提供区间 OHLCV、前后复权价格、涨跌幅、均线、成交额、波动率和最近交易日摘要。
2. 基本面 tool：把现有 AkShare/Tushare 原型升级为稳定财报工具，统一三表、核心指标、同比/环比、利润质量、资产负债和现金流检查。
3. 公告 tool：优先接巨潮等官方披露源，用于年报、季报、重大事项公告和问询函等高可信文本。
4. 新闻 tool：先做来源可追踪的轻量聚合、去重、缓存和摘要。爬虫可以作为补充，但不能绕过来源记录和时间戳。

## 当前实现状态

已完成第一条可跑通的规则版单股票研究链路，并接入了第一版 LLM 归纳切片：

```text
POST /research/single-symbol
  -> ResearchService
  -> SingleSymbolResearchWorkflow
  -> ResearchOrchestrator
  -> FundamentalAgent
  -> tools/financials.py
  -> AkShareProvider + JsonFileCache
  -> optional ResearchSynthesisAgent
  -> DeepSeek / OpenAI-compatible LLM
```

当前 `FundamentalAgent` 还不是 LLM Agent，而是基于确定性规则解释财务工具输出。
它已经可以对 A股单股票给出结构化的 `rating`、`confidence`、`thesis`、`findings` 和 `open_questions`。
配置 LLM 后，最终 `thesis` 可以由 LLM 基于结构化结果重新归纳；结构化 facts 仍来自规则版 workflow 和确定性 tools。

日 K 行情 tool 已完成第一版：`tools/market_data.py` 可以基于 `MarketDataProvider` 读取真实日线数据，并输出区间表现、均线、成交量/成交额、波动率、最大回撤和最近日 K 明细。实际数据源优先使用 `QuantMysqlMarketDataProvider` 读取 `quant` MySQL。
`data_quality` 由工具层生成，用于提示返回根数不足、成交量/成交额为 `NULL` 或 `0`、以及交易日间隔较大的情况。本地已用 `quant` MySQL 验证 `600519` 的日 K 摘要链路可用。

## 下一步方向

短期优先把 DeepSeek 与确定性 tools 打通。

下一步建议：

1. 新增聊天式入口，让调用方只传用户原话和页面上下文，由 `re_agent` 判断是否触发股票研究、行情查询、财报分析或新闻检索。
2. 把日 K 行情 tool 接入聊天式研究入口，约束 LLM 不编造价格数据。
3. 梳理 `quant` MySQL 多数据源同日记录的优先级和去重策略，避免同一交易日重复进入统计窗口。
4. 梳理基本面数据层，确定 AkShare、Tushare、巨潮公告分别承担的边界。
5. 新闻侧先做可追踪来源和缓存，再决定是否需要专门爬虫。
6. 后续再做 `ResearchSession` 持久化、上下文压缩和持续对话。
