# Investment Research Agent

An A-share first investment research agent for long-horizon decision support.

The project starts from the data layer, then grows into tools, workflows, and agents.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

For A-share data providers:

```bash
python -m pip install -e ".[cn-data,dev]"
```

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md).

## Data Source Strategy

- A-shares are the first-class market.
- Prefer official disclosure documents for source-of-truth reports and announcements.
- Prefer structured providers for normalized financial statement data.
- Use crawling only as a fallback for original documents or unsupported fields.
- Keep provider-specific schemas behind adapters so the agent layer sees normalized data.

Planned providers:

- A-shares: Tushare for structured statements if a token is available; AkShare for fast prototyping; CNINFO for announcement/report source documents.
- HK equities: HKEX filings and market data providers later.
- US equities: SEC EDGAR JSON APIs, already kept as an extension provider.

## SEC User Agent

SEC requests should include a descriptive user agent. Set:

```bash
export RE_AGENT_SEC_USER_AGENT="your-name your-email@example.com"
```
