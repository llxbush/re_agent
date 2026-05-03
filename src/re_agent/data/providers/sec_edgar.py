from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from re_agent.data.models import (
    CompanyIdentity,
    FilingDocument,
    FinancialMetric,
    Market,
    StatementType,
)
from re_agent.data.providers.base import FinancialDataProvider

SEC_DATA_BASE_URL = "https://data.sec.gov"
SEC_SUBMISSIONS_URL = f"{SEC_DATA_BASE_URL}/submissions"
SEC_COMPANYFACTS_URL = f"{SEC_DATA_BASE_URL}/api/xbrl/companyfacts"
SEC_TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"


class SecEdgarError(RuntimeError):
    """Raised when SEC EDGAR data cannot be fetched or parsed."""


def default_json_fetcher(url: str, user_agent: str) -> dict[str, Any]:
    request = Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise SecEdgarError(f"SEC request failed with HTTP {exc.code}: {url}") from exc


@dataclass
class SecEdgarProvider(FinancialDataProvider):
    """Financial data provider backed by official SEC EDGAR JSON APIs."""

    user_agent: str | None = None
    fetch_json: Callable[[str, str], dict[str, Any]] = default_json_fetcher

    def __post_init__(self) -> None:
        if self.user_agent is None:
            self.user_agent = os.getenv("RE_AGENT_SEC_USER_AGENT", "re-agent research contact@example.com")

    def get_company(self, symbol: str) -> CompanyIdentity:
        ticker_map = self._ticker_map()
        item = ticker_map.get(symbol.upper())
        if item is None:
            raise SecEdgarError(f"Unknown SEC ticker: {symbol}")

        return CompanyIdentity(
            symbol=symbol.upper(),
            market=Market.US,
            name=item.get("title"),
            cik=self._format_cik(item["cik_str"]),
        )

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        company = self.get_company(symbol)
        submissions = self._submissions(company.cik)
        recent = submissions.get("filings", {}).get("recent", {})

        filings: list[FilingDocument] = []
        for index, form in enumerate(recent.get("form", [])):
            if forms and form not in forms:
                continue

            filed_at = _parse_date(_safe_list_get(recent, "filingDate", index))
            if filed_at is None:
                continue

            accession_number = _safe_list_get(recent, "accessionNumber", index)
            primary_document = _safe_list_get(recent, "primaryDocument", index)
            report_date = _parse_date(_safe_list_get(recent, "reportDate", index))
            source_url = self._filing_url(company.cik or "", accession_number, primary_document)

            filings.append(
                FilingDocument(
                    symbol=company.symbol,
                    market=Market.US,
                    accession_number=accession_number,
                    form=form,
                    filed_at=filed_at,
                    report_date=report_date,
                    primary_document=primary_document,
                    source_url=source_url,
                )
            )

        return filings

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        company = self.get_company(symbol)
        facts = self._companyfacts(company.cik)
        us_gaap = facts.get("facts", {}).get("us-gaap", {})

        metrics: list[FinancialMetric] = []
        for metric_name, metric_payload in us_gaap.items():
            statement_type = _statement_type_for_metric(metric_name)
            if statement_type is None:
                continue

            for unit, rows in metric_payload.get("units", {}).items():
                for row in rows:
                    parsed = _financial_metric_from_sec_row(
                        symbol=company.symbol,
                        metric_name=metric_name,
                        statement_type=statement_type,
                        unit=unit,
                        row=row,
                    )
                    if parsed is not None:
                        metrics.append(parsed)

        return metrics

    def _ticker_map(self) -> dict[str, dict[str, Any]]:
        payload = self.fetch_json(SEC_TICKER_MAP_URL, self.user_agent or "")
        return {item["ticker"].upper(): item for item in payload.values()}

    def _submissions(self, cik: str | None) -> dict[str, Any]:
        if not cik:
            raise SecEdgarError("CIK is required for SEC submissions")
        return self.fetch_json(f"{SEC_SUBMISSIONS_URL}/CIK{cik}.json", self.user_agent or "")

    def _companyfacts(self, cik: str | None) -> dict[str, Any]:
        if not cik:
            raise SecEdgarError("CIK is required for SEC companyfacts")
        return self.fetch_json(f"{SEC_COMPANYFACTS_URL}/CIK{cik}.json", self.user_agent or "")

    @staticmethod
    def _format_cik(cik: int | str) -> str:
        return str(cik).zfill(10)

    @staticmethod
    def _filing_url(cik: str, accession_number: str, primary_document: str | None) -> str:
        compact_accession = accession_number.replace("-", "")
        cik_without_padding = str(int(cik))
        if primary_document:
            return f"https://www.sec.gov/Archives/edgar/data/{cik_without_padding}/{compact_accession}/{primary_document}"
        return f"https://www.sec.gov/Archives/edgar/data/{cik_without_padding}/{compact_accession}/"


def _financial_metric_from_sec_row(
    symbol: str,
    metric_name: str,
    statement_type: StatementType,
    unit: str,
    row: dict[str, Any],
) -> FinancialMetric | None:
    value = row.get("val")
    period_end = _parse_date(row.get("end"))
    if value is None or period_end is None:
        return None

    return FinancialMetric(
        symbol=symbol,
        market=Market.US,
        statement_type=statement_type,
        metric=metric_name,
        value=float(value),
        unit=unit,
        period_end=period_end,
        fiscal_year=row.get("fy"),
        fiscal_period=row.get("fp"),
        form=row.get("form"),
        filed_at=_parse_date(row.get("filed")),
        source=row.get("accn"),
        raw=row,
    )


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _safe_list_get(payload: dict[str, list[Any]], key: str, index: int) -> Any:
    values = payload.get(key, [])
    if index >= len(values):
        return None
    return values[index]


def _statement_type_for_metric(metric_name: str) -> StatementType | None:
    income_metrics = {
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "CostOfRevenue",
        "GrossProfit",
        "OperatingIncomeLoss",
        "NetIncomeLoss",
        "EarningsPerShareBasic",
        "EarningsPerShareDiluted",
    }
    balance_sheet_metrics = {
        "Assets",
        "AssetsCurrent",
        "Liabilities",
        "LiabilitiesCurrent",
        "StockholdersEquity",
        "CashAndCashEquivalentsAtCarryingValue",
        "AccountsReceivableNetCurrent",
        "InventoryNet",
    }
    cash_flow_metrics = {
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInInvestingActivities",
        "NetCashProvidedByUsedInFinancingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment",
    }

    if metric_name in income_metrics:
        return StatementType.INCOME
    if metric_name in balance_sheet_metrics:
        return StatementType.BALANCE_SHEET
    if metric_name in cash_flow_metrics:
        return StatementType.CASH_FLOW
    return None

