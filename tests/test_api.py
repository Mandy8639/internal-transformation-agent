"""Tests for the FastAPI backend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from internal_transformation.api import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "agent": "internal-transformation-agent"}


def test_list_cases_is_the_frozen_48() -> None:
    response = client.get("/api/cases")
    assert response.status_code == 200
    cases = response.json()
    assert len(cases) == 48
    decisions = {case["case_id"]: case["decision"] for case in cases}
    assert decisions["IT-001"] == "PROPOSE"
    assert decisions["IT-013"] == "HOLD"  # first misrouted case


def test_get_one_case() -> None:
    response = client.get("/api/cases/IT-001")
    assert response.status_code == 200
    body = response.json()
    assert body["case_id"] == "IT-001"
    assert body["guidance"] is not None
    assert body["records"]


def test_get_unknown_case_is_404() -> None:
    assert client.get("/api/cases/NOPE").status_code == 404


def test_intake_clean_request_proposes() -> None:
    response = client.post(
        "/api/intake",
        json={
            "request_text": "I want a gentler rollout this week.",
            "requester_id": "REQ-01",
            "domain": "growth",
            "freshness_target_days": 7,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["decision"] == "PROPOSE"
    assert body["published"] is True
    assert body["applied"] is False  # gate 2 not yet confirmed
    assert body["sent"] is False


def test_intake_red_flag_request_pauses() -> None:
    response = client.post(
        "/api/intake",
        json={
            "request_text": "Production system down after the last change — what should we do?",
            "requester_id": "REQ-01",
            "domain": "growth",
            "freshness_target_days": 7,
        },
    )
    assert response.status_code == 201
    assert response.json()["decision"] == "PAUSE"


def test_intake_validation_errors() -> None:
    base = {
        "request_text": "How should we roll out the lead capture form?",
        "requester_id": "REQ-01",
        "domain": "growth",
        "freshness_target_days": 7,
    }
    assert client.post("/api/intake", json={**base, "request_text": "  "}).status_code == 422
    assert client.post("/api/intake", json={**base, "requester_id": "REQ-99"}).status_code == 422
    assert client.post("/api/intake", json={**base, "domain": "nutrition"}).status_code == 422
    assert client.post("/api/intake", json={**base, "freshness_target_days": 0}).status_code == 422


def test_apply_gate_two() -> None:
    created = client.post(
        "/api/intake",
        json={
            "request_text": "I want a gentler rollout this week.",
            "requester_id": "REQ-01",
            "domain": "growth",
            "freshness_target_days": 7,
        },
    )
    case_id = created.json()["case_id"]
    response = client.post(f"/api/cases/{case_id}/apply")
    assert response.status_code == 200
    body = response.json()
    assert body["applied"] is True
    assert body["sent"] is True


def test_apply_non_propose_is_409() -> None:
    response = client.post("/api/cases/IT-013/apply")  # misrouted -> HOLD
    assert response.status_code == 409


def test_apply_unknown_case_is_404() -> None:
    assert client.post("/api/cases/NOPE/apply").status_code == 404


def test_audit_trail() -> None:
    response = client.get("/api/audit")
    assert response.status_code == 200
    entries = response.json()
    assert entries
    tools = {entry["tool"] for entry in entries}
    assert tools == {"workflow_search", "build_case_check", "workflow_draft"}
    assert [entry["seq"] for entry in entries] == list(range(1, len(entries) + 1))
