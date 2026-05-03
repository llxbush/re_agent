from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchRequest:
    symbol: str
    market: str = "CN"


class ResearchService:
    """协调单股票或股票池的研究工作流。"""

    def generate_single_symbol_report(self, request: ResearchRequest) -> str:
        raise NotImplementedError
