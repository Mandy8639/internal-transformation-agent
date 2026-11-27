"""Tests for the three allowlisted tools."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from internal_transformation.packet import case_from_dict
from internal_transformation.tools import (
    ALLOWED_TOOLS,
    WorkflowPlan,
    dependency_search,
    workflow_draft,
    fitting_records,
    workflow_search,
    read_case,
    build_case_check,
    record_by_id,
)
from tests.conftest import clean_case, record_dict


def test_exactly_three_allowlisted_tools() -> None:
    assert ALLOWED_TOOLS == ("workflow_search", "build_case_check", "workflow_draft")


def test_workflow_search_returns_freshest_first() -> None:
    case = case_from_dict(clean_case())
    matches = workflow_search(case)
    assert [m.record.id for m in matches] == ["STP-01", "STP-04"]


def test_workflow_search_excludes_other_domain() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-12")]  # marketing, case is growth
    assert workflow_search(case_from_dict(case_data)) == []


def test_workflow_search_excludes_restricted_record() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-28")]  # visible to REQ-03 only
    case_data["domain"] = "sales"
    assert workflow_search(case_from_dict(case_data)) == []


def test_workflow_search_excludes_duplicates() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("D001")]  # duplicate of STP-01
    assert workflow_search(case_from_dict(case_data)) == []


def test_workflow_search_excludes_unknown_schema_and_freshness() -> None:
    case_data = clean_case()
    case_data["domain"] = "marketing"
    case_data["records"] = [record_dict("STP-17")]  # schema unknown
    assert workflow_search(case_from_dict(case_data)) == []
    case_data["records"] = [record_dict("STP-06")]  # freshness unknown
    assert workflow_search(case_from_dict(case_data)) == []


def test_workflow_search_excludes_stale_records() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-10")]  # 14d stale, domain max 7d
    assert workflow_search(case_from_dict(case_data)) == []


def test_dependency_search_matches_change_keyword() -> None:
    case_data = clean_case()
    case_data["request_text"] = "We need a migration for partner lead import."
    case_data["records"] = [record_dict("STP-10")]
    case = case_from_dict(case_data)
    step = case.records[0]
    dependencies = dependency_search(case, step)
    assert dependencies
    assert all(d.change_type == "migration" for d in dependencies)
    assert dependencies[0].name == "PARTNER-IMPORT-MIGRATION"


def test_dependency_search_excludes_untested_for_restricted_step() -> None:
    case_data = clean_case()
    case_data["request_text"] = "Give me a migration plan."
    case_data["records"] = [record_dict("STP-05")]  # no production change (untested enrichment)
    case = case_from_dict(case_data)
    dependencies = dependency_search(case, case.records[0])
    assert dependencies == []  # its only knowledge record is untested


def test_dependency_search_without_keyword_returns_all_safe() -> None:
    case = case_from_dict(clean_case())
    dependencies = dependency_search(case, case.records[0])
    assert len(dependencies) == 1
    assert dependencies[0].name == "LEAD-CAPTURE-PLAYBOOK"


def test_build_case_check_returns_validated_plan() -> None:
    case = case_from_dict(clean_case())
    check = build_case_check(case)
    assert check.safe is True
    assert check.contraindications == []
    assert check.plan is not None
    assert check.plan.plan_id == "PLAN-STP-01"
    assert check.approval_id == "APR-01"  # first corpus approval chain for growth


def test_build_case_check_flags_contraindication() -> None:
    case_data = clean_case()
    case_data["request_text"] = "Deploy this to production now."
    case_data["records"] = [record_dict("STP-05")]  # no production change (untested enrichment)
    check = build_case_check(case_from_dict(case_data))
    assert check.safe is False
    assert len(check.contraindications) == 1
    assert "untested enrichment" in check.contraindications[0]
    assert check.plan is None


def test_build_case_check_raises_without_matching_step() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-12")]  # marketing, case is growth
    case_data["domain"] = "sales"
    with pytest.raises(ValueError, match="no governed step record"):
        build_case_check(case_from_dict(case_data))


def test_workflow_draft_is_draft_only() -> None:
    case = case_from_dict(clean_case())
    workflow = workflow_draft(case, "STP-01")
    assert workflow.status == "draft"
    assert workflow.shared is False
    assert workflow.sent is False
    assert workflow.leader_message.sent is False
    assert workflow.step_id == "STP-01"
    assert workflow.plan is not None


def test_workflow_draft_redacts_pii() -> None:
    case_data = clean_case()
    case_data["records"] = [record_dict("STP-02")]  # description carries email + phone
    case_data["required_evidence"] = ["STP-02:schema", "STP-02:freshness"]
    workflow = workflow_draft(case_from_dict(case_data), "STP-02")
    assert "p.nair@cascade-consumer.example" not in workflow.summary
    assert "212-555-0147" not in workflow.summary
    assert "[EMAIL REDACTED]" in workflow.summary
    assert "[PHONE REDACTED]" in workflow.summary
    assert "p.nair@cascade-consumer.example" not in workflow.leader_message.body


def test_workflow_draft_raises_for_non_matching_step() -> None:
    case = case_from_dict(clean_case())
    with pytest.raises(ValueError, match="not a confirmed match"):
        workflow_draft(case, "STP-12")


def test_workflow_plan_rejects_bad_ranges() -> None:
    with pytest.raises(ValidationError):
        WorkflowPlan(
            plan_id="PLAN-STP-01",
            plan_name="Workflow for LEAD-CAPTURE-PLAYBOOK in Lead capture form",
            phases=0,
            steps=8,
            duration_days=21,
            risk="low",
            rollback_hours=24,
        )
    with pytest.raises(ValidationError):
        WorkflowPlan(
            plan_id="PLAN-STP-01",
            plan_name="Workflow for LEAD-CAPTURE-PLAYBOOK in Lead capture form",
            phases=3,
            steps=8,
            duration_days=21,
            risk="extreme",
            rollback_hours=24,
        )


def test_read_case_rejects_malformed_cases() -> None:
    case_data = clean_case()
    del case_data["request_text"]
    with pytest.raises(ValueError, match="missing required field"):
        read_case(case_data)
    case_data = clean_case()
    case_data["requester_id"] = "REQ-99"
    with pytest.raises(ValueError, match="unknown requester"):
        read_case(case_data)
    case_data = clean_case()
    case_data["domain"] = "nutrition"
    with pytest.raises(ValueError, match="unknown domain"):
        read_case(case_data)


def test_record_by_id() -> None:
    record = record_by_id("STP-01")
    assert record.id == "STP-01"
    assert record.kind == "step"
    with pytest.raises(ValueError, match="unknown record"):
        record_by_id("M999")


def test_fitting_records() -> None:
    records = fitting_records("REQ-01", "growth", 7)
    assert records
    assert all(r["kind"] == "step" for r in records)
    assert all(r["domain"] == "growth" for r in records)
    freshness = [r["freshness_days"] for r in records]
    assert freshness == sorted(freshness)  # freshest first
    assert records[0]["id"] == "STP-02"  # freshest growth step (1d)
