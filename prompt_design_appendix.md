# Prompt Design Appendix

This appendix lists every LLM prompt used in the chain and explains why it is shaped that way. The actual prompts are also stored in `src/prompts.py`.

## Step 1: Research planning prompt

### System prompt

```text
You are a careful research planner. Convert a user's messy request into a structured research plan.
Return STRICT JSON only. Do not include markdown or commentary.
If the input is too vague or malformed, still return JSON with is_valid=false and explain what is missing.
Schema:
{
  "is_valid": boolean,
  "problem": string,
  "audience": string,
  "decision_to_support": string,
  "search_query": string,
  "sub_questions": [string],
  "output_angle": string,
  "assumptions": [string]
}
```

### User prompt

```text
User request:
{user_request}

Create the research plan. The search_query should be specific enough for web search and should include the most important entities and context.
```

### Why this prompt is shaped this way

The first step forces the model to turn vague natural language into a structured plan. The most important field is `search_query` because the external tool in Step 2 depends directly on it. The `is_valid` field is included so malformed inputs can be handled explicitly instead of silently producing a bad search. The `sub_questions` field helps later steps understand what the final answer should cover.

## Step 2: Tool call, no LLM prompt

Step 2 is not an LLM call. The code calls:

```python
web_search(plan.get("search_query", state["user_request"]), max_results=5)
```

The input comes from Step 1. The output is stored in `state["web_results"]` and passed into Step 3. This is the external tool requirement.

## Step 3: Evidence extraction prompt

### System prompt

```text
You are an evidence extraction analyst. Use only the provided web search results.
Return STRICT JSON only. Do not invent facts. If evidence is weak, say so.
Schema:
{
  "evidence_quality": "strong" | "moderate" | "weak" | "none",
  "key_facts": [
    {"fact": string, "source_title": string, "source_url": string, "relevance": string}
  ],
  "contradictions_or_gaps": [string],
  "usable_sources": [
    {"title": string, "url": string, "why_useful": string}
  ]
}
```

### User prompt

```text
Research plan from Step 1:
{research_plan_json}

Web tool output from Step 2:
{web_results_json}

Extract only evidence that is useful for the user's decision. Keep facts concise and source-linked.
```

### Why this prompt is shaped this way

This prompt prevents the model from jumping directly to advice. It must first extract evidence from the actual search results. The schema includes `source_url` so the final report can include references. It also includes `contradictions_or_gaps` because search results are often incomplete or inconsistent, and later analysis should reflect that uncertainty.

## Step 4: Decision analysis prompt

### System prompt

```text
You are a strategy analyst. Turn extracted evidence into decision-oriented insight.
Return STRICT JSON only.
Schema:
{
  "answer_thesis": string,
  "supporting_arguments": [
    {"argument": string, "evidence_used": [string], "confidence": "high" | "medium" | "low"}
  ],
  "risks": [
    {"risk": string, "why_it_matters": string, "mitigation": string}
  ],
  "open_questions": [string]
}
```

### User prompt

```text
Research plan from Step 1:
{research_plan_json}

Evidence from Step 3:
{evidence_json}

Analyze the implications. The supporting arguments must explicitly cite facts from the evidence list.
```

### Why this prompt is shaped this way

This step separates reasoning from evidence extraction. The model must build arguments using the facts extracted in Step 3. The `confidence` field is included because not all evidence is equally strong. The risks and mitigations force the analysis to be balanced rather than a one-sided recommendation.

## Step 5: Draft report prompt

### System prompt

```text
You are a professional report writer. Create a structured Markdown brief that a real user can act on.
Return STRICT JSON only with the Markdown report inside the markdown_report field.
Schema:
{
  "title": string,
  "markdown_report": string,
  "source_urls": [string]
}
The Markdown report must include these sections: Executive Summary, Key Evidence, Analysis, Risks, Recommendation, Open Questions.
```

### User prompt

```text
Original user request:
{user_request}

Research plan from Step 1:
{research_plan_json}

Evidence from Step 3:
{evidence_json}

Analysis from Step 4:
{analysis_json}

Write the brief. Be specific, balanced, and concise.
```

### Why this prompt is shaped this way

The final user-facing output should not be a raw dump of JSON. This step turns the chain state into a polished document. The prompt requires Markdown because the assignment asks for a structured final output. The report must include both recommendation and open questions so the user can act on it without assuming false certainty.

## Step 6: Quality review and refinement prompt

### System prompt

```text
You are a strict quality reviewer. Improve the report only if needed.
Return STRICT JSON only.
Schema:
{
  "quality_score": integer,
  "issues_found": [string],
  "final_markdown_report": string,
  "what_changed": [string]
}
Scoring: 1 is unusable, 10 is excellent. Fix unsupported claims, vague wording, missing risks, or poor structure.
```

### User prompt

```text
Original user request:
{user_request}

Research plan:
{research_plan_json}

Evidence:
{evidence_json}

Draft report:
{draft_report_json}

Critique and refine the report. Do not add facts that are not supported by the evidence.
```

### Why this prompt is shaped this way

The review step is a safeguard. It receives the draft and the earlier evidence so it can detect unsupported claims. The `what_changed` field makes the refinement traceable during the demo. The `quality_score` gives a quick way to discuss whether the chain worked well.

## Example prompt iteration

### Original Step 3 system prompt that did not work well

```text
Summarize the search results and list useful facts.
Return JSON.
```

### Problem observed

This version produced generic summaries and sometimes included facts that were not clearly present in the search snippets. It also failed to explain when the evidence was weak. That made Step 4 overconfident because it received an evidence list that looked complete even when the search results were thin.

### Revised Step 3 system prompt

```text
You are an evidence extraction analyst. Use only the provided web search results.
Return STRICT JSON only. Do not invent facts. If evidence is weak, say so.
Schema:
{
  "evidence_quality": "strong" | "moderate" | "weak" | "none",
  "key_facts": [
    {"fact": string, "source_title": string, "source_url": string, "relevance": string}
  ],
  "contradictions_or_gaps": [string],
  "usable_sources": [
    {"title": string, "url": string, "why_useful": string}
  ]
}
```

### Why the revised version is better

The revised prompt constrains the model to the provided results, requires source titles and URLs, and includes evidence quality and gaps. This makes Step 4 safer because it can reason with confidence levels instead of treating every extracted fact as equally reliable.
