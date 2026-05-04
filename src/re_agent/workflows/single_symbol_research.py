from __future__ import annotations

from dataclasses import dataclass

from re_agent.workflows.research_orchestrator import ResearchOrchestrator, ResearchResult


@dataclass(frozen=True)
class SingleSymbolResearchWorkflow:
    """单股票研究入口。

    这个类负责定义“单股票研究”这个用例边界，不负责写死研究步骤。
    具体步骤由 ResearchOrchestrator 根据 objective 和 context 动态推进。
    """

    orchestrator: ResearchOrchestrator
    default_objective: str = "判断该股票是否值得进入长期观察池"

    def run(self, symbol: str, objective: str | None = None) -> ResearchResult:
        """执行一次单股票研究。"""
        return self.orchestrator.run(
            symbol=symbol,
            objective=objective or self.default_objective,
            scope="single_symbol",
        )
