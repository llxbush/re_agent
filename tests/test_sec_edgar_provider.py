from __future__ import annotations

from re_agent.data.models import StatementType
from re_agent.data.providers.sec_edgar import SecEdgarProvider


def test_sec_provider_normalizes_company_filings_and_metrics() -> None:
    def fake_fetch_json(url: str, user_agent: str) -> dict:
        assert user_agent == "test@example.com"

        if url.endswith("company_tickers.json"):
            return {
                "0": {
                    "cik_str": 320193,
                    "ticker": "AAPL",
                    "title": "Apple Inc.",
                }
            }

        if url.endswith("CIK0000320193.json") and "/submissions/" in url:
            return {
                "filings": {
                    "recent": {
                        "accessionNumber": ["0000320193-24-000123"],
                        "form": ["10-K"],
                        "filingDate": ["2024-11-01"],
                        "reportDate": ["2024-09-28"],
                        "primaryDocument": ["aapl-20240928.htm"],
                    }
                }
            }

        if url.endswith("CIK0000320193.json") and "/companyfacts/" in url:
            return {
                "facts": {
                    "us-gaap": {
                        "Revenues": {
                            "units": {
                                "USD": [
                                    {
                                        "val": 391035000000,
                                        "end": "2024-09-28",
                                        "fy": 2024,
                                        "fp": "FY",
                                        "form": "10-K",
                                        "filed": "2024-11-01",
                                        "accn": "0000320193-24-000123",
                                    }
                                ]
                            }
                        }
                    }
                }
            }

        raise AssertionError(f"Unexpected URL: {url}")

    provider = SecEdgarProvider(user_agent="test@example.com", fetch_json=fake_fetch_json)

    company = provider.get_company("aapl")
    assert company.symbol == "AAPL"
    assert company.cik == "0000320193"

    filings = provider.get_recent_filings("AAPL", forms={"10-K"})
    assert len(filings) == 1
    assert filings[0].source_url.endswith("/aapl-20240928.htm")

    metrics = provider.get_financial_metrics("AAPL")
    assert len(metrics) == 1
    assert metrics[0].statement_type is StatementType.INCOME
    assert metrics[0].metric == "Revenues"
    assert metrics[0].value == 391035000000

