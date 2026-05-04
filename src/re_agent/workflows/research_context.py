from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ResearchFact:
    """研究过程中沉淀的已验证事实。"""

    source: str
    content: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {
            "source": self.source,
            "content": self.content,
            "evidence": self.evidence,
        }


@dataclass
class ResearchFinding:
    """研究过程中形成的判断、风险或观察点。"""

    category: str
    title: str
    detail: str
    sentiment: str
    source_task_id: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {
            "category": self.category,
            "title": self.title,
            "detail": self.detail,
            "sentiment": self.sentiment,
            "source_task_id": self.source_task_id,
            "evidence": self.evidence,
        }


@dataclass
class ResearchObservation:
    """一次任务执行后的观察结果。"""

    task_id: str
    task_kind: str
    summary: str
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {
            "task_id": self.task_id,
            "task_kind": self.task_kind,
            "summary": self.summary,
            "payload": self.payload,
        }


@dataclass
class ResearchContext:
    """动态研究流程的外部上下文和可压缩状态池。"""

    symbol: str
    objective: str
    scope: str
    facts: list[ResearchFact] = field(default_factory=list)
    findings: list[ResearchFinding] = field(default_factory=list)
    observations: list[ResearchObservation] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    summaries: dict[str, str] = field(default_factory=dict)

    def add_open_question(self, question: str) -> None:
        """记录未解决问题，并避免重复。"""
        if question not in self.open_questions:
            self.open_questions.append(question)

    def latest_observation(self, task_kind: str) -> ResearchObservation | None:
        """返回某类任务的最近一次观察。"""
        for observation in reversed(self.observations):
            if observation.task_kind == task_kind:
                return observation
        return None

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构，供 API、摘要压缩器或调试使用。"""
        return {
            "symbol": self.symbol,
            "objective": self.objective,
            "scope": self.scope,
            "facts": [fact.to_dict() for fact in self.facts],
            "findings": [finding.to_dict() for finding in self.findings],
            "observations": [observation.to_dict() for observation in self.observations],
            "open_questions": self.open_questions,
            "summaries": self.summaries,
        }
