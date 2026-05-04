from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ResearchTaskKind(str, Enum):
    """动态研究流程支持的任务类型。"""

    FUNDAMENTAL = "fundamental"
    RISK_REVIEW = "risk_review"


class ResearchTaskStatus(str, Enum):
    """研究任务的执行状态。"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass
class ResearchTask:
    """动态研究流程中的单个任务。"""

    task_id: str
    kind: ResearchTaskKind
    question: str
    priority: int
    reason: str
    status: ResearchTaskStatus = ResearchTaskStatus.PENDING
    result_summary: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {
            "task_id": self.task_id,
            "kind": self.kind.value,
            "question": self.question,
            "priority": self.priority,
            "reason": self.reason,
            "status": self.status.value,
            "result_summary": self.result_summary,
            "error": self.error,
            "metadata": self.metadata,
        }


@dataclass
class ResearchPlan:
    """研究任务队列和执行状态。"""

    tasks: list[ResearchTask] = field(default_factory=list)

    def add_task(self, task: ResearchTask) -> None:
        """加入任务；同类未完成任务已存在时不重复加入。"""
        if self.has_task(kind=task.kind, status_not_in={ResearchTaskStatus.SKIPPED, ResearchTaskStatus.FAILED}):
            return
        self.tasks.append(task)

    def next_pending_task(self) -> ResearchTask | None:
        """取最高优先级的待执行任务。"""
        pending = [task for task in self.tasks if task.status is ResearchTaskStatus.PENDING]
        if not pending:
            return None
        return sorted(pending, key=lambda task: task.priority, reverse=True)[0]

    def has_task(
        self,
        kind: ResearchTaskKind,
        status_not_in: set[ResearchTaskStatus] | None = None,
    ) -> bool:
        """检查是否已有某类任务。"""
        for task in self.tasks:
            if task.kind is not kind:
                continue
            if status_not_in is not None and task.status in status_not_in:
                continue
            return True
        return False

    def completed_kinds(self) -> set[ResearchTaskKind]:
        """返回已完成的任务类型。"""
        return {task.kind for task in self.tasks if task.status is ResearchTaskStatus.COMPLETED}

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构。"""
        return {"tasks": [task.to_dict() for task in self.tasks]}
