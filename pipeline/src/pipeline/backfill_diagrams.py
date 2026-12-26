"""Backfill structured diagrams and pre-rendered SVGs for existing lessons."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pipeline.config import load_config
from pipeline.diagram_svg import save_diagram_svg
from pipeline.storage import write_track_index
from pipeline.validator import validate_lesson

# Source-grounded diagrams keyed by lesson id.
DIAGRAMS: dict[str, dict[str, Any]] = {
    "agentic-ai__dry-run-and-confirmation-gates__2026-12-26": {
        "title": "Dry-Run & Confirmation Gate Flow",
        "layout": "flow",
        "nodes": [
            {"id": "req", "label": "Agent Tool Call", "sublabel": "Proposes sensitive action", "role": "start"},
            {"id": "dry", "label": "Dry-Run Preview", "sublabel": "Inspect planned changes", "role": "process"},
            {"id": "gate", "label": "Human Approval Gate", "sublabel": "Approve or reject call", "role": "decision"},
            {"id": "exec", "label": "Execute or Abort", "sublabel": "Run only when approved", "role": "end"},
        ],
        "edges": [
            {"from": "req", "to": "dry", "label": "preview"},
            {"from": "dry", "to": "gate", "label": "pause"},
            {"from": "gate", "to": "exec", "label": "decision"},
        ],
    },
    "agentic-ai__evaluator-optimizer-pattern__2026-12-26": {
        "title": "Evaluator-Optimizer Loop",
        "layout": "cycle",
        "nodes": [
            {"id": "task", "label": "Task Input", "sublabel": "Prompt + rubric", "role": "start"},
            {"id": "gen", "label": "Generator LLM", "sublabel": "Produces candidate output", "role": "process"},
            {"id": "eval", "label": "Evaluator LLM", "sublabel": "Scores & gives feedback", "role": "decision"},
            {"id": "done", "label": "Accepted Output", "sublabel": "Meets quality bar", "role": "end"},
        ],
        "edges": [
            {"from": "task", "to": "gen", "label": "input"},
            {"from": "gen", "to": "eval", "label": "draft"},
            {"from": "eval", "to": "done", "label": "accepted"},
            {"from": "eval", "to": "gen", "label": "revise"},
        ],
    },
    "agentic-ai__function-calling-basics__2026-12-25": {
        "title": "Function Calling Round-Trip",
        "layout": "flow",
        "nodes": [
            {"id": "user", "label": "User Prompt + Tool Specs", "sublabel": "Sent to model", "role": "start"},
            {"id": "model", "label": "Model Selects Tool", "sublabel": "Returns structured args", "role": "decision"},
            {"id": "app", "label": "App Executes Function", "sublabel": "Calls external API/DB", "role": "process"},
            {"id": "res", "label": "Tool Result to Model", "sublabel": "Generates final answer", "role": "end"},
        ],
        "edges": [
            {"from": "user", "to": "model"},
            {"from": "model", "to": "app", "label": "tool call"},
            {"from": "app", "to": "res", "label": "output"},
        ],
    },
    "agentic-ai__multi-turn-message-history__2026-12-26": {
        "title": "Multi-Turn Conversation State",
        "layout": "cycle",
        "nodes": [
            {"id": "hist", "label": "Message History", "sublabel": "Prior user & assistant turns", "role": "store"},
            {"id": "msg", "label": "New User Turn", "sublabel": "Appended to context", "role": "start"},
            {"id": "llm", "label": "Stateless LLM Call", "sublabel": "Processes full list", "role": "process"},
            {"id": "reply", "label": "Assistant Reply", "sublabel": "Saved back to history", "role": "end"},
        ],
        "edges": [
            {"from": "hist", "to": "msg", "label": "load"},
            {"from": "msg", "to": "llm", "label": "send all"},
            {"from": "llm", "to": "reply"},
            {"from": "reply", "to": "hist", "label": "append"},
        ],
    },
    "agentic-ai__orchestrator-workers-pattern__2026-12-26": {
        "title": "Orchestrator-Workers Pattern",
        "layout": "branch",
        "nodes": [
            {"id": "orch", "label": "Orchestrator LLM", "sublabel": "Breaks task down dynamically", "role": "decision"},
            {"id": "w1", "label": "Worker A", "sublabel": "Subtask 1", "role": "process"},
            {"id": "w2", "label": "Worker B", "sublabel": "Subtask 2", "role": "process"},
            {"id": "w3", "label": "Worker C", "sublabel": "Subtask 3", "role": "process"},
            {"id": "syn", "label": "Synthesize Results", "sublabel": "Combine into final output", "role": "end"},
        ],
        "edges": [
            {"from": "orch", "to": "w1", "label": "delegate"},
            {"from": "orch", "to": "w2", "label": "delegate"},
            {"from": "orch", "to": "w3", "label": "delegate"},
            {"from": "w1", "to": "syn"},
            {"from": "w2", "to": "syn"},
            {"from": "w3", "to": "syn"},
        ],
    },
    "agentic-ai__parallelization-pattern__2026-12-26": {
        "title": "Parallelization (Sectioning / Voting)",
        "layout": "branch",
        "nodes": [
            {"id": "in", "label": "Input Task", "sublabel": "Split or replicate", "role": "start"},
            {"id": "b1", "label": "LLM Call 1", "sublabel": "Section or vote 1", "role": "process"},
            {"id": "b2", "label": "LLM Call 2", "sublabel": "Section or vote 2", "role": "process"},
            {"id": "b3", "label": "LLM Call 3", "sublabel": "Section or vote 3", "role": "process"},
            {"id": "agg", "label": "Aggregator", "sublabel": "Merge or pick consensus", "role": "end"},
        ],
        "edges": [
            {"from": "in", "to": "b1"},
            {"from": "in", "to": "b2"},
            {"from": "in", "to": "b3"},
            {"from": "b1", "to": "agg"},
            {"from": "b2", "to": "agg"},
            {"from": "b3", "to": "agg"},
        ],
    },
    "agentic-ai__prompt-chaining-pattern__2026-12-26": {
        "title": "Prompt Chaining with Gate",
        "layout": "flow",
        "nodes": [
            {"id": "in", "label": "Initial Input", "sublabel": "Raw task data", "role": "start"},
            {"id": "s1", "label": "LLM Call 1", "sublabel": "First transformation", "role": "process"},
            {"id": "gate", "label": "Programmatic Gate", "sublabel": "Validate intermediate result", "role": "decision"},
            {"id": "s2", "label": "LLM Call 2 -> Output", "sublabel": "Final polished step", "role": "end"},
        ],
        "edges": [
            {"from": "in", "to": "s1"},
            {"from": "s1", "to": "gate", "label": "check"},
            {"from": "gate", "to": "s2", "label": "pass"},
        ],
    },
    "agentic-ai__react-agent-loop__2026-12-25": {
        "title": "ReAct Loop: Reason + Act",
        "layout": "cycle",
        "nodes": [
            {"id": "goal", "label": "Task / Question", "sublabel": "User objective", "role": "start"},
            {"id": "thought", "label": "Thought (Reason)", "sublabel": "Plan next action", "role": "process"},
            {"id": "act", "label": "Action + Observation", "sublabel": "Call tool, read result", "role": "decision"},
            {"id": "ans", "label": "Final Answer", "sublabel": "Grounded in observations", "role": "end"},
        ],
        "edges": [
            {"from": "goal", "to": "thought"},
            {"from": "thought", "to": "act", "label": "act"},
            {"from": "act", "to": "ans", "label": "solved"},
            {"from": "act", "to": "thought", "label": "observe"},
        ],
    },
    "agentic-ai__read-only-vs-mutating-tools__2026-12-26": {
        "title": "MCP Tool Discovery & Annotations",
        "layout": "flow",
        "nodes": [
            {"id": "srv", "label": "MCP Server", "sublabel": "Exposes tool definitions", "role": "store"},
            {"id": "ann", "label": "Tool Metadata & Hints", "sublabel": "Read-only vs mutating", "role": "decision"},
            {"id": "llm", "label": "Model Selects Tool", "sublabel": "Based on prompt context", "role": "process"},
            {"id": "call", "label": "Client Invokes Tool", "sublabel": "Applies policy & executes", "role": "end"},
        ],
        "edges": [
            {"from": "srv", "to": "ann", "label": "list tools"},
            {"from": "ann", "to": "llm"},
            {"from": "llm", "to": "call", "label": "invoke"},
        ],
    },
    "agentic-ai__routing-workflow-pattern__2026-12-26": {
        "title": "Intent Routing Workflow",
        "layout": "branch",
        "nodes": [
            {"id": "router", "label": "Classifier / Router LLM", "sublabel": "Detects input intent", "role": "decision"},
            {"id": "h1", "label": "Billing Handler", "sublabel": "Specialized prompt/tool", "role": "process"},
            {"id": "h2", "label": "Tech Support", "sublabel": "Specialized prompt/tool", "role": "process"},
            {"id": "h3", "label": "General Inquiry", "sublabel": "Fallback handler", "role": "process"},
        ],
        "edges": [
            {"from": "router", "to": "h1", "label": "billing"},
            {"from": "router", "to": "h2", "label": "support"},
            {"from": "router", "to": "h3", "label": "other"},
        ],
    },
    "agentic-ai__stop-conditions-and-budgets__2026-12-25": {
        "title": "Agent Loop with Stop Conditions",
        "layout": "cycle",
        "nodes": [
            {"id": "init", "label": "Start + Budget", "sublabel": "Max steps / cost / tokens", "role": "start"},
            {"id": "step", "label": "Agent Step", "sublabel": "LLM call + tool action", "role": "process"},
            {"id": "check", "label": "Stop Condition Check", "sublabel": "Done or limit reached?", "role": "decision"},
            {"id": "exit", "label": "Exit Gracefully", "sublabel": "Return result or fallback", "role": "end"},
        ],
        "edges": [
            {"from": "init", "to": "step"},
            {"from": "step", "to": "check"},
            {"from": "check", "to": "exit", "label": "stop"},
            {"from": "check", "to": "step", "label": "continue"},
        ],
    },
    "agentic-ai__structured-outputs__2026-12-25": {
        "title": "Structured Outputs Enforcement",
        "layout": "flow",
        "nodes": [
            {"id": "schema", "label": "JSON Schema", "sublabel": "Required keys & types", "role": "store"},
            {"id": "req", "label": "Prompt + Schema", "sublabel": "Passed to model API", "role": "start"},
            {"id": "gen", "label": "Constrained Generation", "sublabel": "Adheres to schema rules", "role": "process"},
            {"id": "out", "label": "Typed JSON Output", "sublabel": "Safe for downstream code", "role": "end"},
        ],
        "edges": [
            {"from": "schema", "to": "req"},
            {"from": "req", "to": "gen"},
            {"from": "gen", "to": "out", "label": "valid JSON"},
        ],
    },
    "agentic-ai__system-prompt-design__2026-12-26": {
        "title": "Message Roles & Instruction Hierarchy",
        "layout": "layers",
        "nodes": [
            {"id": "sys", "label": "Developer / System Role", "sublabel": "High-priority behavior & guardrails", "role": "start"},
            {"id": "ctx", "label": "Examples & Context", "sublabel": "Reference data & formatting rules", "role": "store"},
            {"id": "usr", "label": "User Role", "sublabel": "Current task or question", "role": "process"},
            {"id": "asst", "label": "Assistant Output", "sublabel": "Follows role hierarchy", "role": "end"},
        ],
        "edges": [
            {"from": "sys", "to": "ctx"},
            {"from": "ctx", "to": "usr"},
            {"from": "usr", "to": "asst", "label": "generate"},
        ],
    },
    "agentic-ai__tool-schema-definition__2026-12-26": {
        "title": "Tool Schema Declaration Flow",
        "layout": "flow",
        "nodes": [
            {"id": "def", "label": "Define Tool Contract", "sublabel": "Name, description, input schema", "role": "start"},
            {"id": "api", "label": "Send in API Request", "sublabel": "Exposed to model", "role": "process"},
            {"id": "pick", "label": "Model Chooses & Fills Args", "sublabel": "Guided by clear description", "role": "decision"},
            {"id": "run", "label": "Client Runs Tool", "sublabel": "Validates & executes", "role": "end"},
        ],
        "edges": [
            {"from": "def", "to": "api"},
            {"from": "api", "to": "pick"},
            {"from": "pick", "to": "run", "label": "tool_use"},
        ],
    },
    "agentic-ai__workflow-vs-agent__2026-12-25": {
        "title": "Workflow vs. Autonomous Agent",
        "layout": "branch",
        "nodes": [
            {"id": "q", "label": "Task Predictability", "sublabel": "Choose control pattern", "role": "decision"},
            {"id": "wf", "label": "Workflow", "sublabel": "Predefined code paths", "role": "process"},
            {"id": "ag", "label": "Autonomous Agent", "sublabel": "LLM directs tools & loop", "role": "start"},
        ],
        "edges": [
            {"from": "q", "to": "wf", "label": "known steps"},
            {"from": "q", "to": "ag", "label": "open-ended"},
        ],
    },
    "ai-models__self-attention-mechanism__2026-12-26": {
        "title": "Transformer Self-Attention Flow",
        "layout": "layers",
        "nodes": [
            {"id": "emb", "label": "Input Tokens + Positions", "sublabel": "Embedded sequence vectors", "role": "start"},
            {"id": "qkv", "label": "Query, Key, Value", "sublabel": "Compare every token pair", "role": "process"},
            {"id": "wt", "label": "Attention Weights", "sublabel": "Focus on relevant tokens", "role": "decision"},
            {"id": "out", "label": "Contextual Representation", "sublabel": "Passed to next layer", "role": "end"},
        ],
        "edges": [
            {"from": "emb", "to": "qkv"},
            {"from": "qkv", "to": "wt", "label": "score"},
            {"from": "wt", "to": "out", "label": "weighted sum"},
        ],
    },
    "azure-aws-data-ai__azure-ai-foundry-vs-aws-bedrock__2026-12-26": {
        "title": "Managed Enterprise AI Platform Layers",
        "layout": "layers",
        "nodes": [
            {"id": "app", "label": "AI Apps & Agents", "sublabel": "Evaluations, guardrails, orchestration", "role": "start"},
            {"id": "api", "label": "Unified Model API", "sublabel": "Foundry Models vs Bedrock API", "role": "process"},
            {"id": "data", "label": "Enterprise Data & RAG", "sublabel": "ADLS / AI Search vs S3 / Knowledge Bases", "role": "store"},
            {"id": "gov", "label": "Security & Governance", "sublabel": "Entra / Private Link vs IAM / PrivateLink", "role": "end"},
        ],
        "edges": [
            {"from": "app", "to": "api"},
            {"from": "api", "to": "data"},
            {"from": "data", "to": "gov"},
        ],
    },
    "azure-aws-data-ai__iam-and-managed-identity-for-ai__2026-12-26": {
        "title": "Keyless Identity Access for AI",
        "layout": "flow",
        "nodes": [
            {"id": "wk", "label": "AI Workload / Compute", "sublabel": "No hard-coded secrets", "role": "start"},
            {"id": "idp", "label": "Managed Identity / IAM Role", "sublabel": "Issues short-lived token", "role": "decision"},
            {"id": "rbac", "label": "Least-Privilege Policy", "sublabel": "Entra RBAC / IAM Policy", "role": "process"},
            {"id": "res", "label": "Target AI / Data Service", "sublabel": "Authorized access", "role": "store"},
        ],
        "edges": [
            {"from": "wk", "to": "idp", "label": "request token"},
            {"from": "idp", "to": "rbac", "label": "verify"},
            {"from": "rbac", "to": "res", "label": "allow"},
        ],
    },
    "azure-aws-data-ai__private-networking-privatelink-for-ai__2026-12-26": {
        "title": "PrivateLink Network Path",
        "layout": "flow",
        "nodes": [
            {"id": "vnet", "label": "VNet / VPC Workload", "sublabel": "Private subnet", "role": "start"},
            {"id": "ep", "label": "Private Endpoint", "sublabel": "Azure PE / AWS Interface VPCE", "role": "decision"},
            {"id": "bb", "label": "Cloud Backbone", "sublabel": "No public internet traversal", "role": "process"},
            {"id": "paas", "label": "AI / PaaS Service", "sublabel": "Private DNS resolves endpoint", "role": "store"},
        ],
        "edges": [
            {"from": "vnet", "to": "ep", "label": "private IP"},
            {"from": "ep", "to": "bb", "label": "encrypted"},
            {"from": "bb", "to": "paas"},
        ],
    },
    "genai__tokenization-and-bpe__2026-12-26": {
        "title": "LLM Text Generation Request",
        "layout": "flow",
        "nodes": [
            {"id": "in", "label": "Developer Prompt", "sublabel": "Instructions + user input", "role": "start"},
            {"id": "api", "label": "Model API Call", "sublabel": "Sends text to hosted LLM", "role": "process"},
            {"id": "gen", "label": "Predicts Next Tokens", "sublabel": "Generates text response", "role": "process"},
            {"id": "out", "label": "Text Output", "sublabel": "Returned to application", "role": "end"},
        ],
        "edges": [
            {"from": "in", "to": "api"},
            {"from": "api", "to": "gen"},
            {"from": "gen", "to": "out"},
        ],
    },
}


def backfill_all() -> int:
    cfg = load_config()
    assert cfg.paths.diagrams_dir is not None
    updated = 0
    touched_tracks: set[str] = set()

    for lesson_file in sorted(cfg.paths.lessons_dir.rglob("*.json")):
        if lesson_file.name == "index.json":
            continue
        lesson = json.loads(lesson_file.read_text(encoding="utf-8"))
        lid = lesson["id"]
        diagram = DIAGRAMS.get(lid)
        if diagram is None:
            continue
        lesson["diagram"] = diagram
        rel_svg = save_diagram_svg(lesson, cfg.paths.diagrams_dir)
        lesson["diagram_path"] = rel_svg
        lesson["version"] = cfg.pipeline.lesson_version
        validate_lesson(lesson, cfg.paths.schema_file)
        lesson_file.write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        touched_tracks.add(lesson["track"])
        updated += 1

    for track in sorted(touched_tracks):
        write_track_index(cfg.paths.lessons_dir, track)

    return updated


if __name__ == "__main__":
    count = backfill_all()
    print(f"Backfilled diagrams and SVGs for {count} lessons.")
