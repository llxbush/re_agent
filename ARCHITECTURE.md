# Backend Architecture

The backend is designed as a layered system. The agent should call stable internal tools, not vendor-specific APIs directly.

## Target Shape

```mermaid
flowchart TD
    UI["Web / CLI"] --> API["api<br/>FastAPI routes"]
    API --> WF["workflows<br/>research pipelines"]
    WF --> AG["agents<br/>fundamental/news/technical/risk"]
    AG --> TOOLS["tools<br/>agent-callable functions"]
    TOOLS --> SVC["services<br/>business use cases"]
    SVC --> DATA["data<br/>market providers + normalization"]
    SVC --> STORE["storage<br/>repositories + persistence"]
    DATA --> EXT["external sources<br/>Tushare / AkShare / CNINFO / HKEX / SEC"]
    STORE --> DB["Postgres / SQLite"]
```

## Package Layout

```text
src/re_agent/
  api/          FastAPI app, routes, dependency wiring
  agents/       LLM agent definitions and prompts
  core/         settings, logging, common errors
  data/         provider adapters and normalized market models
  services/     application services such as research generation
  storage/      database models and repositories
  tools/        deterministic tools exposed to agents
  workflows/    graph orchestration for multi-step research
```

## Data Layer Direction

The project is A-share first.

- `TushareProvider`: preferred for structured financial statements if a token is available.
- `AkShareProvider`: useful for fast local prototyping and public data exploration.
- `CninfoProvider`: source documents and announcements from official disclosure pages.
- `SecEdgarProvider`: kept for future US equity expansion.

Provider outputs must be normalized into internal dataclasses before any agent sees them.

## Near-Term Development Order

1. Data provider interfaces and normalized models.
2. A-share structured statement provider.
3. Local cache and raw payload archival.
4. Agent-callable data tools.
5. Single-symbol research workflow.
6. Watchlist and investment thesis tracking.

