from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.agents.synthesis import ResearchSynthesisAgent
from re_agent.workflows.research_context import (
    ResearchContext,
    ResearchFact,
    ResearchFinding,
    ResearchObservation,
)
from re_agent.workflows.research_plan import ResearchPlan, ResearchTask, ResearchTaskKind, ResearchTaskStatus


class ResearchPlanner(Protocol):
    """根据当前上下文决定下一步研究任务。"""

    def next_task(self, context: ResearchContext, plan: ResearchPlan) -> ResearchTask | None:
        """返回下一步任务；没有任务时返回 None。"""


class ResearchExecutor(Protocol):
    """执行研究任务并返回观察结果。"""

    def execute(self, task: ResearchTask, context: ResearchContext) -> ResearchObservation:
        """执行任务。"""


class ResearchObserver(Protocol):
    """把任务观察结果写回研究上下文。"""

    def apply(self, context: ResearchContext, task: ResearchTask, observation: ResearchObservation) -> None:
        """更新上下文。"""


class ResearchStopPolicy(Protocol):
    """控制动态研究循环何时停止。"""

    def should_stop(self, context: ResearchContext, plan: ResearchPlan, executed_steps: int) -> bool:
        """判断是否停止。"""


class ResearchSynthesizer(Protocol):
    """把最终上下文整理成研究结果。"""

    def summarize(self, context: ResearchContext, plan: ResearchPlan) -> "ResearchResult":
        """生成最终结果。"""


@dataclass(frozen=True)
class ResearchResult:
    """一次动态研究流程的最终结果。"""

    symbol: str
    objective: str
    scope: str
    rating: str
    confidence: float
    thesis: str
    findings: list[ResearchFinding]
    open_questions: list[str]
    context: ResearchContext
    plan: ResearchPlan
    synthesis: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {
            "symbol": self.symbol,
            "objective": self.objective,
            "scope": self.scope,
            "rating": self.rating,
            "confidence": self.confidence,
            "thesis": self.thesis,
            "findings": [finding.to_dict() for finding in self.findings],
            "open_questions": self.open_questions,
            "synthesis": self.synthesis,
            "context": self.context.to_dict(),
            "plan": self.plan.to_dict(),
        }


@dataclass
class RuleBasedResearchPlanner:
    """规则版 Planner，先提供可测试的动态编排骨架。"""

    def next_task(self, context: ResearchContext, plan: ResearchPlan) -> ResearchTask | None:
        """根据上下文和已完成任务动态追加任务。"""
        completed = plan.completed_kinds()
        if ResearchTaskKind.FUNDAMENTAL not in completed:
            plan.add_task(
                ResearchTask(
                    task_id=_make_task_id(plan, ResearchTaskKind.FUNDAMENTAL),
                    kind=ResearchTaskKind.FUNDAMENTAL,
                    question="公司最近财务表现是否支持当前研究目标？",
                    priority=100,
                    reason="单股票研究需要先建立基本面事实底座。",
                )
            )

        if (
            ResearchTaskKind.FUNDAMENTAL in completed
            and context.findings
            and not plan.has_task(ResearchTaskKind.RISK_REVIEW)
        ):
            plan.add_task(
                ResearchTask(
                    task_id=_make_task_id(plan, ResearchTaskKind.RISK_REVIEW),
                    kind=ResearchTaskKind.RISK_REVIEW,
                    question="当前基本面结论中最需要反证或继续验证的点是什么？",
                    priority=80,
                    reason="根据已形成的发现追加反方审查，避免只顺着正向结论推进。",
                )
            )

        return plan.next_pending_task()


@dataclass
class RuleBasedResearchExecutor:
    """规则版任务执行器，负责调用具体专家 Agent 或确定性审查步骤。"""

    fundamental_agent: FundamentalAgent

    def execute(self, task: ResearchTask, context: ResearchContext) -> ResearchObservation:
        """执行单个研究任务。"""
        if task.kind is ResearchTaskKind.FUNDAMENTAL:
            analysis = self.fundamental_agent.analyze(context.symbol)
            payload = analysis.to_dict()
            return ResearchObservation(
                task_id=task.task_id,
                task_kind=task.kind.value,
                summary=analysis.thesis,
                payload=payload,
            )

        if task.kind is ResearchTaskKind.RISK_REVIEW:
            payload = _build_rule_based_risk_review(context)
            return ResearchObservation(
                task_id=task.task_id,
                task_kind=task.kind.value,
                summary=payload["summary"],
                payload=payload,
            )

        raise ValueError(f"不支持的研究任务类型：{task.kind}")


@dataclass
class DefaultResearchObserver:
    """默认 Observer，把 observation 归档到结构化上下文。"""

    def apply(self, context: ResearchContext, task: ResearchTask, observation: ResearchObservation) -> None:
        """把任务结果写回 context。"""
        context.observations.append(observation)
        context.summaries[task.kind.value] = observation.summary

        if task.kind is ResearchTaskKind.FUNDAMENTAL:
            _apply_fundamental_observation(context, observation)
        elif task.kind is ResearchTaskKind.RISK_REVIEW:
            for question in observation.payload.get("open_questions", []):
                context.add_open_question(question)


@dataclass(frozen=True)
class StepLimitStopPolicy:
    """按最大步数控制研究循环。"""

    max_steps: int = 6

    def should_stop(self, context: ResearchContext, plan: ResearchPlan, executed_steps: int) -> bool:
        """达到最大步数时停止。"""
        return executed_steps >= self.max_steps


@dataclass
class DefaultResearchSynthesizer:
    """默认 Synthesizer，汇总当前上下文中的关键结论。"""

    def summarize(self, context: ResearchContext, plan: ResearchPlan) -> ResearchResult:
        """生成最终研究结果。"""
        fundamental = context.latest_observation(ResearchTaskKind.FUNDAMENTAL.value)
        if fundamental is None:
            rating = "insufficient_data"
            confidence = 0.0
            thesis = f"{context.symbol}：研究尚未形成可用基本面结论。"
        else:
            rating = str(fundamental.payload.get("rating", "neutral"))
            confidence = float(fundamental.payload.get("confidence", 0.0))
            thesis = str(fundamental.payload.get("thesis", fundamental.summary))

        return ResearchResult(
            symbol=context.symbol,
            objective=context.objective,
            scope=context.scope,
            rating=rating,
            confidence=confidence,
            thesis=thesis,
            findings=list(context.findings),
            open_questions=list(context.open_questions),
            context=context,
            plan=plan,
            synthesis={"mode": "rule_based"},
        )


@dataclass(frozen=True)
class AgentResearchSynthesizer:
    """由研究归纳 Agent 完成最终 synthesize 阶段。"""

    synthesis_agent: ResearchSynthesisAgent
    fallback_synthesizer: ResearchSynthesizer = field(default_factory=DefaultResearchSynthesizer)

    def summarize(self, context: ResearchContext, plan: ResearchPlan) -> ResearchResult:
        """先生成规则版结果，再交给归纳 Agent 生成自然语言 thesis。"""
        baseline = self.fallback_synthesizer.summarize(context, plan)
        synthesis = self.synthesis_agent.synthesize(_build_synthesis_payload(baseline))
        thesis = synthesis.content or baseline.thesis
        return ResearchResult(
            symbol=baseline.symbol,
            objective=baseline.objective,
            scope=baseline.scope,
            rating=baseline.rating,
            confidence=baseline.confidence,
            thesis=thesis,
            findings=baseline.findings,
            open_questions=baseline.open_questions,
            context=baseline.context,
            plan=baseline.plan,
            synthesis={
                "mode": "llm",
                "provider": synthesis.provider,
                "model": synthesis.model,
                "fallback_mode": baseline.synthesis.get("mode", "rule_based"),
            },
        )


@dataclass
class ResearchOrchestrator:
    """动态研究流程编排器。

    这是 workflows 层的核心：维护 context，循环执行 plan -> act -> observe，
    并把最终状态交给 synthesizer 生成结果。
    """

    executor: ResearchExecutor
    planner: ResearchPlanner = field(default_factory=RuleBasedResearchPlanner)
    observer: ResearchObserver = field(default_factory=DefaultResearchObserver)
    stop_policy: ResearchStopPolicy = field(default_factory=StepLimitStopPolicy)
    synthesizer: ResearchSynthesizer = field(default_factory=DefaultResearchSynthesizer)

    def run(self, symbol: str, objective: str, scope: str = "single_symbol") -> ResearchResult:
        """执行一次动态研究。"""
        context = ResearchContext(symbol=symbol, objective=objective, scope=scope)
        plan = ResearchPlan()
        executed_steps = 0

        while True:
            task = self.planner.next_task(context, plan)
            if task is None:
                break

            task.status = ResearchTaskStatus.RUNNING
            try:
                observation = self.executor.execute(task, context)
            except Exception as exc:
                task.status = ResearchTaskStatus.FAILED
                task.error = str(exc)
                raise

            self.observer.apply(context, task, observation)
            task.status = ResearchTaskStatus.COMPLETED
            task.result_summary = observation.summary
            executed_steps += 1

            if self.stop_policy.should_stop(context, plan, executed_steps):
                break

        return self.synthesizer.summarize(context, plan)


def _make_task_id(plan: ResearchPlan, kind: ResearchTaskKind) -> str:
    return f"{len(plan.tasks) + 1:02d}_{kind.value}"


def _apply_fundamental_observation(context: ResearchContext, observation: ResearchObservation) -> None:
    payload = observation.payload
    context.facts.append(
        ResearchFact(
            source=observation.task_kind,
            content=str(payload.get("thesis", observation.summary)),
            evidence={
                "rating": payload.get("rating"),
                "confidence": payload.get("confidence"),
            },
        )
    )

    for sentiment, key in (
        ("positive", "strengths"),
        ("concern", "concerns"),
        ("watch", "watch_items"),
    ):
        for finding in payload.get(key, []):
            context.findings.append(
                ResearchFinding(
                    category=str(finding.get("category", "unknown")),
                    title=str(finding.get("title", "")),
                    detail=str(finding.get("detail", "")),
                    sentiment=sentiment,
                    source_task_id=observation.task_id,
                    evidence=dict(finding.get("evidence") or {}),
                )
            )


def _build_rule_based_risk_review(context: ResearchContext) -> dict[str, Any]:
    concerns = [finding for finding in context.findings if finding.sentiment == "concern"]
    watch_items = [finding for finding in context.findings if finding.sentiment == "watch"]

    open_questions = [
        f"需要验证「{finding.title}」：{finding.detail}"
        for finding in [*concerns, *watch_items][:5]
    ]
    if not open_questions:
        open_questions.append("当前结论缺少明显反证，后续需要结合公告、行业和估值继续验证。")

    summary = f"反方审查生成 {len(open_questions)} 个待验证问题。"
    return {
        "summary": summary,
        "concerns": [finding.to_dict() for finding in concerns],
        "watch_items": [finding.to_dict() for finding in watch_items],
        "open_questions": open_questions,
    }


def _build_synthesis_payload(result: ResearchResult) -> dict[str, Any]:
    """构造给 LLM 归纳 Agent 的紧凑事实 payload。"""
    return {
        "symbol": result.symbol,
        "objective": result.objective,
        "scope": result.scope,
        "rating": result.rating,
        "confidence": result.confidence,
        "baseline_thesis": result.thesis,
        "findings": [finding.to_dict() for finding in result.findings],
        "open_questions": result.open_questions,
        "completed_tasks": [
            task.to_dict()
            for task in result.plan.tasks
            if task.status is ResearchTaskStatus.COMPLETED
        ],
    }
