from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.agents.synthesis import ResearchSynthesisAgent
from re_agent.core.config import Settings, get_settings
from re_agent.data.providers.akshare_provider import AkShareProvider
from re_agent.llm import create_llm_client
from re_agent.storage.cache import JsonFileCache
from re_agent.workflows import (
    AgentResearchSynthesizer,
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
    def create_default(
        cls,
        cache_dir: Path | str = ".data/cache",
        periods: int = 8,
        settings: Settings | None = None,
    ) -> "ResearchService":
        """创建本地默认研究服务。

        默认版本使用 AkShare + 文件缓存 + 规则版动态 workflow，适合本地原型和 API 调试。
        配置真实 LLM 后，最终 synthesize 阶段会交给 ResearchSynthesisAgent。
        """
        settings = settings or get_settings()
        provider = AkShareProvider(cache=JsonFileCache(Path(cache_dir)))
        fundamental_agent = FundamentalAgent(provider, periods=periods)
        synthesizer = _create_research_synthesizer(settings)
        executor = RuleBasedResearchExecutor(fundamental_agent=fundamental_agent)
        if synthesizer is None:
            orchestrator = ResearchOrchestrator(executor=executor)
        else:
            orchestrator = ResearchOrchestrator(executor=executor, synthesizer=synthesizer)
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


def _create_research_synthesizer(settings: Settings) -> AgentResearchSynthesizer | None:
    llm_client = create_llm_client(settings, allow_fake=False)
    if llm_client is None:
        return None
    return AgentResearchSynthesizer(
        synthesis_agent=ResearchSynthesisAgent(
            llm_client=llm_client,
            model=settings.llm_model,
        )
    )
