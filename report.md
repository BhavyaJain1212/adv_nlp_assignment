# Written Report: Multi-Step OpenAI Research Brief Agent

## Problem statement

The agent solves the problem of turning a broad, messy research question into a decision-ready brief. The user may ask something like, “Should a student AI startup focus on university admissions chatbots or internal admin automation in India?” A single LLM prompt can produce a smooth answer, but it cannot reliably separate what it knows from what needs current evidence. It may also jump directly to a recommendation without clarifying the decision, identifying sub-questions, or checking whether evidence supports the conclusion.

This task benefits from multi-step chaining because the final answer depends on intermediate artifacts. The system first needs to understand the user’s actual decision, then retrieve external information, then extract usable facts from the retrieved results, then reason from those facts, and only then write a polished brief. If any of these stages is skipped, the final output becomes less trustworthy. For example, the analysis step should not reason directly from raw search snippets. It should reason from a structured evidence list that identifies which facts are supported and where the gaps are.

## Chain design

The chain has six steps, five of which are LLM calls and one of which is an external tool call. Every step reads from and writes to a shared Python dictionary called `state`. This makes the chain inspectable during the demo because the evaluator can open `outputs/state_trace.json` and see exactly what each step received and returned.

Step 1 is an LLM planning step. It receives the raw user request and returns a structured research plan. The output includes whether the request is valid, the problem, the audience, the decision to support, a search query, sub-questions, assumptions, and the desired angle of the output. This step is separate because raw user requests are often vague. The web tool needs a clear search query, and later steps need a stable definition of the decision being answered.

Step 2 is the tool step. It takes the search query from Step 1 and runs a web search. If a Tavily key is available, it uses Tavily. If Tavily fails or is not configured, the code falls back to DuckDuckGo HTML search. The tool output is stored as structured data containing the query, source titles, URLs, snippets, and any tool error. This step is separate because current web evidence should not be hallucinated by the model.

Step 3 is an LLM evidence extraction step. It receives the Step 1 research plan and the Step 2 tool output. It returns evidence quality, key facts, source links, contradictions or gaps, and a list of usable sources. This step is separate from analysis because extracting evidence and interpreting evidence are different tasks. Without this step, the analysis step may overuse weak snippets or invent details not present in the search results.

Step 4 is an LLM decision analysis step. It receives the research plan and evidence extraction output. It returns a thesis, supporting arguments, confidence levels, risks, mitigations, and open questions. This step is separate because the final report should not just summarize search results. It should reason from the evidence and explain implications.

Step 5 is an LLM drafting step. It receives the original user request, research plan, evidence, and analysis. It produces a structured Markdown report with an executive summary, key evidence, analysis, risks, recommendation, and open questions. This is separated from Step 4 because writing for a user requires different behavior from analytical reasoning. The report writer must organize, simplify, and make the answer usable.

Step 6 is an LLM quality review and refinement step. It receives the draft report plus the earlier state. It scores quality, identifies issues, and produces the final report. This step catches vague claims, unsupported claims, missing risks, and structure problems. It also gives the demo a clear place to show self-critique and refinement.

## Tool integration

The tool is a web search function in `src/tools.py`. It uses Tavily Search API when `TAVILY_API_KEY` is present and falls back to DuckDuckGo HTML search when the key is missing or Tavily fails. I chose web search because the agent’s output is a research brief, and useful research briefs often require current or externally verifiable information. The tool output enters the chain in Step 3, where the LLM is explicitly instructed to use only the provided search results and not invent facts.

The code handles tool failures honestly. If Tavily fails, the error is recorded in the shared state and DuckDuckGo is attempted. If no results are returned, Step 3 receives an empty result list and should mark evidence quality as weak or none. This is important because failure should propagate through the chain instead of being hidden. A weak evidence step should lead to lower-confidence analysis and a more cautious recommendation.

## Limitations

The main limitation is that search snippets are not the same as full source documents. The agent does not deeply crawl every source, so it may miss nuance that appears only in the full article. The DuckDuckGo fallback is also less reliable than Tavily because public HTML search can change or return noisy results. Another limitation is that the LLM is asked to return strict JSON, but LLMs can occasionally produce malformed JSON. The code includes a JSON extraction helper, but it cannot fix every possible formatting error.

The chain can also break when the user gives a very vague request such as “tell me what to do” or a malformed input like “?????” Step 1 is designed to mark such inputs as invalid, and Step 2 is skipped. However, later LLM steps still run so the system can produce a structured explanation of what is missing. In a production version, I would probably stop earlier and ask a clarification question instead.

The final limitation is that the agent does not rank sources by authority beyond what the LLM infers from titles and snippets. For high-stakes domains such as medical, legal, or investment advice, the chain would need stronger source filters, full-page extraction, and possibly human review.

## Reflection

If I had more time, I would add a source-reading tool after web search. The current tool retrieves titles, URLs, and snippets, but a stronger chain would search first, select the top sources, fetch the full pages, and then extract evidence from the full text. I would also add automated tests with mocked LLM outputs so the code could be tested without spending API credits. Finally, I would make the invalid-input path more interactive: instead of continuing the full chain, the agent would return a structured clarification request and wait for the user to provide missing context.

The most important design lesson is that chaining is useful only when each step transforms the state in a way the next step genuinely needs. A chain of six independent prompts would be artificial. In this project, the search query depends on the planning step, the evidence extraction depends on the web search output, the analysis depends on extracted evidence, and the final report depends on the analysis and the critique. That dependency structure is what makes the agent different from a one-shot prompt.
