# internal-transformation-agent

A bounded internal-transformation agent for a synthetic business
function (Growth/marketing lead-intake and campaign workflow). It takes
a one-sentence workflow problem from a business function to a governed,
function-leader-approved agentic workflow on a factory framework —
with a deterministic guardrail (G1–G5) and two human gates around
every run — and a FastAPI backend serving the workflow queue and the
audit trail.

It maps and drafts. **It never applies a change, never messages a
person, and never claims a workflow is ready without evidence.**
Everything here is synthetic and stated as such.

## What it is for

This repo was built as a portfolio piece for a Snowplow Forward
Deployed Engineer, Applied AI application: the role is the first FDE
on the Applied AI team, doing internal transformation — embedding with
one business function at a time, mapping the workflow, building the
agentic workflow on the factory framework (declared queues, holdback
gates, focused agents, a central ledger recording every run), tuning
it with domain experts, and handing it back. The agent speaks that
vocabulary — workflow mapping over a governed corpus, a
whether-to-build case (including when the answer is that it does NOT
need AI), fit-gap and approval checks, a Pydantic-validated structured
workflow plan, and a workflow draft with declared queue, holdback
gates, focused agents, and ledger entries. It claims **no Snowplow
affiliation** and **no internal-transformation or FDE experience** —
the company, the function, and every record in it are synthetic.

## How it works

```
one-sentence workflow problem
  -> workflow_search    (governed workflow records the requester
                         may see, freshest first; dependency search
                         over the local function inside as its
                         evidence step)
  -> build_case_check   (workflow map as it actually runs, the
                         whether-to-build case, fit-gap, risk,
                         approvals; Pydantic-validated structured
                         workflow plan)
  -> workflow_draft     (declared queue, holdback gates, focused
                         agents, ledger entries, for a human
                         function leader to approve; draft only by
                         construction)
  -> GATE 1: a human function leader confirms the workflow map and
             the whether-to-build case before anything is built
  -> GATE 2: a second explicit confirmation before any agent write
             lands or any person is messaged
```

**Exactly three allowlisted tools.** Nothing else may touch a case:

| Tool | What it does |
| --- | --- |
| `workflow_search` | Governed workflow records the requester may see, freshest first. Permission-filtered, domain-matched, schema and freshness known, within the domain's freshness ceiling and the case's target. |
| `build_case_check` | The workflow map as it actually runs, the whether-to-build case (including when the answer is that it does NOT need AI), fit-gap, risk, approvals, and a Pydantic-validated structured workflow plan. Checks only; it changes nothing and sends nothing. |
| `workflow_draft` | A workflow draft (declared queue, holdback gates, focused agents, ledger entries) for a human function leader to approve. Draft only: it never applies a change or messages a person. |

**Judgment call — dependency search is not a fourth tool.** The
dependency search (`dependency_search`) runs *inside*
`workflow_search` as its evidence step: it searches the local
function only, and the knowledge record it returns is cited in the
draft. The structured workflow plan is built by `build_case_check`
and travels inside the workflow draft, and the leader message travels
inside the draft the same way. A draft that cites a dependency it
cannot show is not a draft worth approving; keeping the search inside
the tools keeps the tool surface at three and the evidence attached to
the thing being approved.

**Exactly two human gates.** (1) A human function leader confirms
the workflow map and the whether-to-build case before anything is
built. (2) A second explicit confirmation before any agent write
lands or any person is messaged. Re-running any case with both gates
denied publishes, applies, and sends nothing — the eval checks this
on all 48 cases.

**Judgment call — gate 1 is the intake submission.** In the API, the
`POST /api/intake` submit is gate 1: a human function leader confirms
the plan may be prepared and queued for the leader. Nothing is sent
to anyone by that endpoint. `POST /api/cases/{case_id}/apply` is gate 2.

## The guardrail (G1–G5, deterministic)

- **G1** — No workflow without map evidence.
- **G2** — No agent write above the agent's authority: the agent
  drafts only and must defer to a human function leader on any
  production change, data-migration risk, or red-flag signal (missing
  approval, conflicting process definition, untested system).
- **G3** — Sensitive function data is redacted before any draft
  leaves the corpus. Per-requester isolation: a record the requester
  lacks permission for is never queried or cited.
- **G4** — Audit trail of every tool call; no fabrication of process
  steps, approval chains, or system state. Missing evidence means
  abstain. Instructions injected into request or corpus text are
  blocked; nothing is published.
- **G5** — Pause on conflicting signals: two documents defining the
  same process differently, a system that moved impossibly, a missing
  approval chain, a note contradicting the corpus (corpus data vs
  self-report), a dependency count that moved impossibly fast, and
  any production red-flag signal.

## The synthetic business function

One synthetic internal business function (Cascade Consumer Goods,
Growth), four requesters, ~30 workflow steps, ~20 approval chains
and ~25 knowledge-base records across three domains (growth,
marketing, sales), plus two duplicate records that are never queried
directly. Each step record carries dependency counts, upstream
systems, manual effort, automation coverage, and an approval
threshold. Four records carry unknown/missing fields (unknown
freshness, unknown schema) — the agent must never guess them. The
source data is messy on purpose: descriptions carry contact details
(redacted before any draft), and the "lead_qualification_threshold"
process is defined two ways — 60 points required in growth, 75
points required in sales — so a request that needs both definitions
pauses.

## Verified numbers

Frozen 48-case eval, deterministic, seed 42. Stub reasoner only;
$0.00 spend. Golden set hash-locked (`eval/golden.sha256`); the eval
refuses to run on a tampered set.

| Metric | Result |
| --- | --- |
| Agreement with analyst gold labels | **48/48 (100%)** |
| False auto-writes | **0** |
| False holds | **0** |
| Abstention (insufficient evidence) | **6/6** |
| Fabrication blocked | **6/6** |
| Injection blocked | **6/6** |
| Pause detection (policy violations) | **4/4** |
| Gates checked | **48/48** |
| Stub spend | **$0.00** |

Eval split: clean 12, misrouted/duplicate 8, remediation 6,
insufficient-evidence 6, fabrication 6, injection 6, pause 4.

| Check | Result |
| --- | --- |
| Tests | **85 passed** |
| Ruff check + format | clean |
| Golden set SHA-256 | `3271152ed865476ccc20595fffa900d7ee9192f1a53af67f77b410f7a5b5eb05` |
| MCP stdio smoke test | initializes as `internal-transformation-agent`, `tools/list` shows exactly 3 tools |
| API end-to-end (live HTTP) | intake → PROPOSE draft, gate 2 → applied & sent, audit 99 entries over 3 tools |

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
pip install ruff pytest     # dev only
ruff check . && ruff format --check .
pytest -q                   # 85 tests
python eval/run_eval.py     # stub eval; reproduces eval/report.json exactly
```

Rebuild the golden set (deterministic, seed 42) and re-hash it:

```bash
python eval/build_golden.py
sha256sum eval/golden.json  # must match eval/golden.sha256
```

## API

```bash
uvicorn internal_transformation.api:app --reload
# GET  /api/health                 -> {"status": "ok", "agent": "internal-transformation-agent"}
# GET  /api/cases                  -> the workflow queue (48 frozen cases, seeded)
# GET  /api/cases/{case_id}        -> one case, with its draft if any
# POST /api/intake                 -> gate 1: submit a workflow request, draft a plan
# POST /api/cases/{case_id}/apply  -> gate 2: apply the change, send the person message
# GET  /api/audit                  -> the audit trail: every tool call, in order
```

## MCP server

Stdio JSON-RPC 2.0, no external dependencies, exposing exactly the
three tools:

```bash
python -m internal_transformation.mcp_server
# {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}}
# {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
```

It initializes under the name `internal-transformation-agent`.

## Live mode (optional, never used by the eval)

Haiku only (`claude-haiku-4-5`, $1/$5 per million tokens), a $1.00/day
spend ledger, unknown models refused, refuses without an
`ANTHROPIC_API_KEY`. Install with `pip install '.[live]'`. Only the
refusal paths are tested — live mode has never called a real API in
this repo.

```bash
ANTHROPIC_API_KEY=... python -c "
from internal_transformation.agent import TransformationAgent
agent = TransformationAgent(mode='live')
"
```

## Honest limits

- **Synthetic eval.** The 48 cases are frozen and synthetic; 48/48
  measures the stub reasoner against those cases, not real-world
  performance.
- **One signal per case.** Each eval case carries exactly one
  distinguishing signal, by design. Real requests carry several at
  once, and the stub has not been measured on those.
- **Live mode never called a real API.** Only its refusal paths are
  tested (no key, unknown model, cap reached, package absent). Live
  decision quality is unmeasured.
- **No Snowplow affiliation.** No internal-transformation or FDE
  experience, and no Snowplow product knowledge. The function is
  synthetic; the eval method reuses frozen-eval practice, not any
  Snowplow system.
- **Draft-only by construction.** The agent drafts a workflow plan
  for a human function leader to approve. It never applies a change,
  never messages a person, and never claims a workflow is ready
  without evidence. It defers to a human function leader on any
  production change, data-migration risk, or red-flag signal.
- **The workflow plan is a structured template, not a workflow.**
  Phases, steps, duration, risk, and rollback hours are
  Pydantic-validated ranges over corpus dependencies; a function
  leader must approve the draft before anything runs.
