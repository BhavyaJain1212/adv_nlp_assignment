"""Multi-step OpenAI research brief agent.

Chain overview:
1. LLM: turn user request into structured research plan
2. Tool: run web search using the query from Step 1
3. LLM: extract source-linked evidence from tool output
4. LLM: analyze implications from evidence
5. LLM: draft structured report
6. LLM: critique and refine final report

Every step reads/writes the shared `state` dictionary.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .llm_client import OpenAIClient
from .prompts import (
    STEP1_SYSTEM,
    STEP1_USER_TEMPLATE,
    STEP2_NO_LLM,
    STEP3_SYSTEM,
    STEP3_USER_TEMPLATE,
    STEP4_SYSTEM,
    STEP4_USER_TEMPLATE,
    STEP5_SYSTEM,
    STEP5_USER_TEMPLATE,
    STEP6_SYSTEM,
    STEP6_USER_TEMPLATE,
)
from .tools import web_search


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def build_initial_state(user_request: str) -> Dict[str, Any]:
    return {
        "created_at": datetime.utcnow().isoformat() + "Z",
        "user_request": user_request,
        "steps": [],
        "errors": [],
    }


def _log(message: str, verbose: bool) -> None:
    if verbose:
        print(message, flush=True)


def step1_plan(state: Dict[str, Any], llm: OpenAIClient, verbose: bool = True) -> None:
    _log("[1/6] Planning the research brief...", verbose)
    user_prompt = STEP1_USER_TEMPLATE.format(user_request=state["user_request"])
    output = llm.chat_json(
        system_prompt=STEP1_SYSTEM,
        user_prompt=user_prompt,
        label="Step 1: research plan",
    )
    state["research_plan"] = output
    state["steps"].append(
        {"step": 1, "type": "llm", "name": "research_plan", "input": user_prompt, "output": output}
    )
    _log(f"[1/6] Plan ready. Search query: {output.get('search_query', '(none)')}", verbose)


def step2_search(state: Dict[str, Any], verbose: bool = True) -> None:
    plan = state["research_plan"]
    if not plan.get("is_valid", False):
        _log("[2/6] Skipping web search because the request was marked invalid.", verbose)
        state["web_results"] = {
            "tool": "skipped",
            "query": "",
            "answer": "",
            "results": [],
            "tool_error": "Skipped because Step 1 marked the user request invalid.",
        }
    else:
        query = plan.get("search_query", state["user_request"])
        _log(f"[2/6] Searching the web for: {query}", verbose)
        state["web_results"] = web_search(query, max_results=5)

    state["steps"].append(
        {
            "step": 2,
            "type": "tool",
            "name": "web_search",
            "input": {"description": STEP2_NO_LLM, "query": plan.get("search_query", "")},
            "output": state["web_results"],
        }
    )
    result_count = len(state["web_results"].get("results", []))
    tool = state["web_results"].get("tool", "web_search")
    _log(f"[2/6] Search complete via {tool}. Results found: {result_count}", verbose)


def step3_extract_evidence(state: Dict[str, Any], llm: OpenAIClient, verbose: bool = True) -> None:
    _log("[3/6] Extracting source-linked evidence from search results...", verbose)
    user_prompt = STEP3_USER_TEMPLATE.format(
        research_plan_json=dumps(state["research_plan"]),
        web_results_json=dumps(state["web_results"]),
    )
    output = llm.chat_json(
        system_prompt=STEP3_SYSTEM,
        user_prompt=user_prompt,
        label="Step 3: evidence extraction",
    )
    state["evidence"] = output
    state["steps"].append(
        {"step": 3, "type": "llm", "name": "evidence_extraction", "input": user_prompt, "output": output}
    )
    _log(f"[3/6] Evidence extracted. Quality: {output.get('evidence_quality', 'unknown')}", verbose)


def step4_analyze(state: Dict[str, Any], llm: OpenAIClient, verbose: bool = True) -> None:
    _log("[4/6] Analyzing implications and trade-offs...", verbose)
    user_prompt = STEP4_USER_TEMPLATE.format(
        research_plan_json=dumps(state["research_plan"]),
        evidence_json=dumps(state["evidence"]),
    )
    output = llm.chat_json(
        system_prompt=STEP4_SYSTEM,
        user_prompt=user_prompt,
        label="Step 4: decision analysis",
    )
    state["analysis"] = output
    state["steps"].append(
        {"step": 4, "type": "llm", "name": "decision_analysis", "input": user_prompt, "output": output}
    )
    _log(f"[4/6] Analysis complete. Thesis: {output.get('thesis', 'not provided')}", verbose)


def step5_draft_report(state: Dict[str, Any], llm: OpenAIClient, verbose: bool = True) -> None:
    _log("[5/6] Drafting the structured Markdown report...", verbose)
    user_prompt = STEP5_USER_TEMPLATE.format(
        user_request=state["user_request"],
        research_plan_json=dumps(state["research_plan"]),
        evidence_json=dumps(state["evidence"]),
        analysis_json=dumps(state["analysis"]),
    )
    output = llm.chat_json(
        system_prompt=STEP5_SYSTEM,
        user_prompt=user_prompt,
        max_tokens=2400,
        label="Step 5: draft report",
    )
    state["draft_report"] = output
    state["steps"].append(
        {"step": 5, "type": "llm", "name": "draft_report", "input": user_prompt, "output": output}
    )
    _log("[5/6] Draft report ready.", verbose)


def step6_refine_report(state: Dict[str, Any], llm: OpenAIClient, verbose: bool = True) -> None:
    _log("[6/6] Reviewing and refining the final answer...", verbose)
    user_prompt = STEP6_USER_TEMPLATE.format(
        user_request=state["user_request"],
        research_plan_json=dumps(state["research_plan"]),
        evidence_json=dumps(state["evidence"]),
        draft_report_json=dumps(state["draft_report"]),
    )
    output = llm.chat_json(
        system_prompt=STEP6_SYSTEM,
        user_prompt=user_prompt,
        max_tokens=2600,
        label="Step 6: final refinement",
    )
    state["final"] = output
    state["steps"].append(
        {"step": 6, "type": "llm", "name": "quality_review_and_refine", "input": user_prompt, "output": output}
    )
    _log(f"[6/6] Final report ready. Quality score: {output.get('quality_score', 'unknown')}", verbose)


def run_agent(
    user_request: str,
    output_dir: str = "outputs",
    verbose: bool = True,
    stream: bool = True,
) -> Dict[str, Any]:
    state = build_initial_state(user_request)
    llm = OpenAIClient(stream=stream)
    _log(f"Starting research agent with model: {llm.model}", verbose)

    try:
        step1_plan(state, llm, verbose=verbose)
        step2_search(state, verbose=verbose)
        step3_extract_evidence(state, llm, verbose=verbose)
        step4_analyze(state, llm, verbose=verbose)
        step5_draft_report(state, llm, verbose=verbose)
        step6_refine_report(state, llm, verbose=verbose)
    except Exception as exc:  # noqa: BLE001 - preserved for demo/debugging
        _log(f"Agent stopped with {type(exc).__name__}: {exc}", verbose)
        state["errors"].append({"error_type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        _log(f"Saving outputs to: {output_dir}", verbose)
        save_outputs(state, output_dir=output_dir)

    return state


def save_outputs(state: Dict[str, Any], output_dir: str = "outputs") -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "state_trace.json"
    state_path.write_text(dumps(state), encoding="utf-8")

    final = state.get("final", {})
    final_report = final.get("final_markdown_report") or state.get("draft_report", {}).get("markdown_report")
    if final_report:
        (out / "final_report.md").write_text(final_report, encoding="utf-8")
