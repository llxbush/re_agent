from __future__ import annotations

from datetime import date

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.data.models import FinancialMetric, Market, StatementType
from re_agent.workflows import (
    ResearchOrchestrator,
    ResearchTaskStatus,
    RuleBasedResearchExecutor,
    SingleSymbolResearchWorkflow,
)


class WeakWorkflowProvider:
    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        assert symbol == "600519"
        if statement_type is StatementType.INCOME:
            return [
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 120.0, date(2023, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 60.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 90.0, date(2024, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 40.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.BALANCE_SHEET:
            return [
                _metric(statement_type, "TOTAL_ASSETS", 100.0, date(2024, 12, 31)),
                _metric(statement_type, "TOTAL_LIABILITIES", 80.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.CASH_FLOW:
            return [_metric(statement_type, "NETCASH_OPERATE", 10.0, date(2024, 12, 31))]
        return []


def test_research_orchestrator_runs_dynamic_plan_act_observe_loop() -> None:
    orchestrator = _orchestrator()

    result = orchestrator.run(
        symbol="600519",
        objective="判断该股票是否值得进入长期观察池",
    )

    assert result.rating == "negative"
    assert result.scope == "single_symbol"
    assert result.open_questions
    assert [task.kind.value for task in result.plan.tasks] == ["fundamental", "risk_review"]
    assert {task.status for task in result.plan.tasks} == {ResearchTaskStatus.COMPLETED}
    assert [observation.task_kind for observation in result.context.observations] == [
        "fundamental",
        "risk_review",
    ]
    assert any(finding.sentiment == "concern" for finding in result.findings)

    payload = result.to_dict()
    assert payload["context"]["open_questions"] == result.open_questions
    assert payload["plan"]["tasks"][0]["status"] == "completed"
    assert payload["synthesis"]["mode"] == "rule_based"


def test_single_symbol_research_workflow_is_entrypoint_not_fixed_pipeline() -> None:
    workflow = SingleSymbolResearchWorkflow(orchestrator=_orchestrator())

    result = workflow.run("600519")

    assert result.objective == workflow.default_objective
    assert result.scope == "single_symbol"
    assert result.plan.tasks[0].kind.value == "fundamental"


def _orchestrator() -> ResearchOrchestrator:
    fundamental_agent = FundamentalAgent(WeakWorkflowProvider(), periods=2)
    return ResearchOrchestrator(executor=RuleBasedResearchExecutor(fundamental_agent))


def _metric(
    statement_type: StatementType,
    metric: str,
    value: float,
    period_end: date,
) -> FinancialMetric:
    return FinancialMetric(
        symbol="600519",
        market=Market.CN,
        statement_type=statement_type,
        metric=metric,
        value=value,
        unit="CNY",
        period_end=period_end,
        fiscal_year=period_end.year,
        fiscal_period="年报",
        filed_at=date(period_end.year + 1, 4, 1),
        source="fake",
    )
