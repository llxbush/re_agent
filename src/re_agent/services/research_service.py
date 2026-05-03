from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchRequest:
    symbol: str
    market: str = "CN"


class ResearchService:
    """Coordinates research workflows for one symbol or a stock pool."""

    def generate_single_symbol_report(self, request: ResearchRequest) -> str:
        raise NotImplementedError

