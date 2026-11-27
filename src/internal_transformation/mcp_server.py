"""Minimal MCP server (stdio JSON-RPC 2.0), no external dependencies.

Exposes the three allowlisted tools over the Model Context Protocol:
tools/list and tools/call. Run: python -m internal_transformation.mcp_server
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict

from internal_transformation.tools import (
    ALLOWED_TOOLS,
    workflow_draft,
    workflow_search,
    build_case_check,
    read_case,
)

TOOLS = {
    "workflow_search": {
        "description": "Governed system-landscape records the requester may see, freshest first.",
        "inputSchema": {
            "type": "object",
            "properties": {"case": {"type": "object"}},
            "required": ["case"],
        },
    },
    "build_case_check": {
        "description": "The approval chain, fit-gap, risk, approvals, and a "
        "Pydantic-validated structured workflow plan. Checks only; "
        "it changes no system and sends nothing.",
        "inputSchema": {
            "type": "object",
            "properties": {"case": {"type": "object"}},
            "required": ["case"],
        },
    },
    "workflow_draft": {
        "description": "Draft a workflow plan plus handoff playbook for "
        "one matching step, for a human function leader to approve. "
        "Draft only: it never applies a system change or messages a "
        "person; the structured workflow plan and the leader message "
        "travel inside the draft.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case": {"type": "object"},
                "step_id": {"type": "string"},
            },
            "required": ["case", "step_id"],
        },
    },
}


def _json_default(value: object) -> object:
    """Serialise Pydantic models (the workflow plan) to dicts."""
    if hasattr(value, "model_dump"):
        return value.model_dump()
    return str(value)


def _tool_result(payload: object) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2, default=_json_default)}]
    }


def handle(request: dict) -> dict | None:
    """Handle one JSON-RPC request. Returns None for notifications."""
    method = request.get("method", "")
    request_id = request.get("id")
    params = request.get("params", {}) or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "internal-transformation-agent", "version": "0.1.0"},
                "capabilities": {"tools": {}},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method.startswith("notifications/"):
        return None
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "tools": [
                    {"name": name, **spec} for name, spec in TOOLS.items() if name in ALLOWED_TOOLS
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments", {}) or {}
        try:
            if name == "workflow_search":
                case = read_case(arguments["case"])
                matches = workflow_search(case)
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": _tool_result([asdict(match) for match in matches]),
                }
            if name == "build_case_check":
                case = read_case(arguments["case"])
                check = build_case_check(case)
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": _tool_result(asdict(check)),
                }
            if name == "workflow_draft":
                case = read_case(arguments["case"])
                workflow = workflow_draft(case, arguments["step_id"])
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": _tool_result(asdict(workflow)),
                }
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32602, "message": f"unknown tool: {name}"},
            }
        except (KeyError, ValueError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32602, "message": str(exc)},
            }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": f"unknown method: {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
