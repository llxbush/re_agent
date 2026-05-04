# 后端架构

后端按分层架构设计。Agent 应该调用稳定的内部工具，而不是直接依赖某个外部数据源的 API。

## 目标结构

```mermaid
flowchart TD
    UI["Web / CLI"] --> API["api<br/>FastAPI 路由"]
    API --> WF["workflows<br/>研究流程编排"]
    WF --> AG["agents<br/>财报/消息/技术/风险"]
    AG --> TOOLS["tools<br/>Agent 可调用工具"]
    TOOLS --> SVC["services<br/>业务用例编排"]
    SVC --> DATA["data<br/>数据源适配与归一化"]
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

## 近期开发顺序

1. 数据 Provider 接口和归一化模型。
2. A股结构化财报 Provider。
3. 本地缓存和原始响应归档。
4. Agent 可调用的数据工具。
5. 单股票研究工作流。
6. Watchlist 和投资假设追踪。
