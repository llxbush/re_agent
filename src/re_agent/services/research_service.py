from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.data.providers.akshare_provider import AkShareProvider
from re_agent.storage.cache import JsonFileCache
from re_agent.workflows import (
    ResearchOrchestrator,
    ResearchResult,
    RuleBasedResearchExecutor,
    SingleSymbolResearchWorkflow,
)


@dataclass(frozen=True)
class ResearchRequest:
    symbol: str
    market: str = "CN"
    objective: str | None = None


@dataclass(frozen=True)
class ResearchService:
    """协调单股票或股票池的研究工作流。"""

    single_symbol_workflow: SingleSymbolResearchWorkflow

    @classmethod
    def create_default(cls, cache_dir: Path | str = ".data/cache", periods: int = 8) -> "ResearchService":
        """创建本地默认研究服务。

        默认版本使用 AkShare + 文件缓存 + 规则版动态 workflow，适合本地原型和 API 调试。
        """
        provider = AkShareProvider(cache=JsonFileCache(Path(cache_dir)))
        fundamental_agent = FundamentalAgent(provider, periods=periods)
        orchestrator = ResearchOrchestrator(
            executor=RuleBasedResearchExecutor(fundamental_agent=fundamental_agent)
        )
        return cls(single_symbol_workflow=SingleSymbolResearchWorkflow(orchestrator=orchestrator))

    def generate_single_symbol_report(self, request: ResearchRequest) -> ResearchResult:
        """生成单股票研究结果。"""
        symbol = request.symbol.strip()
        if not symbol:
            raise ValueError("symbol 不能为空")
        if request.market.upper() != "CN":
            raise ValueError("当前版本仅支持 A股市场 CN")

        return self.single_symbol_workflow.run(
            symbol=symbol,
            objective=request.objective,
        )
