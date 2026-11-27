"""Tests for the MCP server (stdio JSON-RPC 2.0)."""

from __future__ import annotations

import json

from internal_transformation.mcp_server import handle
from tests.conftest import clean_case


def _result(response: dict) -> object:
    assert response["jsonrpc"] == "2.0"
    assert "error" not in response
    text = response["result"]["content"][0]["text"]
    return json.loads(text)


def test_initialize_names_the_server() -> None:
    response = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert response["result"]["serverInfo"]["name"] == "internal-transformation-agent"


def test_ping() -> None:
    response = handle({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert response["result"] == {}


def test_notification_returns_none() -> None:
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_list_shows_exactly_three_tools() -> None:
    response = handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    names = [tool["name"] for tool in response["result"]["tools"]]
    assert names == ["workflow_search", "build_case_check", "workflow_draft"]


def test_call_workflow_search() -> None:
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "workflow_search", "arguments": {"case": clean_case()}},
        }
    )
    matches = _result(response)
    assert [m["record"]["id"] for m in matches] == ["STP-01", "STP-04"]


def test_call_build_case_check() -> None:
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "build_case_check", "arguments": {"case": clean_case()}},
        }
    )
    check = _result(response)
    assert check["safe"] is True
    assert check["plan"] is not None


def test_call_workflow_draft() -> None:
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "workflow_draft",
                "arguments": {"case": clean_case(), "step_id": "STP-01"},
            },
        }
    )
    workflow = _result(response)
    assert workflow["status"] == "draft"
    assert workflow["step_id"] == "STP-01"


def test_call_unknown_tool_returns_error() -> None:
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "deploy", "arguments": {}},
        }
    )
    assert response["error"]["code"] == -32602
    assert "unknown tool" in response["error"]["message"]


def test_call_with_bad_case_returns_error() -> None:
    case_data = clean_case()
    case_data["requester_id"] = "REQ-99"
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {"name": "workflow_search", "arguments": {"case": case_data}},
        }
    )
    assert response["error"]["code"] == -32602


def test_unknown_method_returns_error() -> None:
    response = handle({"jsonrpc": "2.0", "id": 9, "method": "resources/list"})
    assert response["error"]["code"] == -32601
