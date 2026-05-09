# OpenAI Multi-Step Research Brief Agent

This project is a complete submission for the **Build a Multi-Step LLM Agent** assignment. It uses the **OpenAI API** for all LLM calls and a web-search tool step to gather external evidence.

## What the agent does

The agent converts a messy user research question into a decision-ready research brief. Example input:

```text
Should a student AI startup focus on university admissions chatbots or internal admin automation in India?
```

The agent then runs a six-step chain:

1. **LLM: Research planning**  
   Converts the user request into a structured research plan with problem, audience, decision, search query, and sub-questions.

2. **Tool: Web search**  
   Uses Tavily if `TAVILY_API_KEY` is available. If not, it falls back to DuckDuckGo HTML search. The search query comes from Step 1.

3. **LLM: Evidence extraction**  
   Reads the tool output and extracts source-linked facts, gaps, and usable sources.

4. **LLM: Decision analysis**  
   Uses the evidence from Step 3 to form a thesis, supporting arguments, risks, mitigations, and open questions.

5. **LLM: Draft report**  
   Produces a structured Markdown brief with executive summary, evidence, analysis, risks, recommendation, and open questions.

6. **LLM: Quality review and refinement**  
   Critiques the draft, fixes unsupported/vague claims, assigns a quality score, and produces the final report.

Every step reads from and writes to a shared Python dictionary called `state`. The complete trace is saved to `outputs/state_trace.json`, so the dependency between steps is explicit and inspectable.

## Why this is not a single prompt

A single prompt could generate a plausible answer, but it would likely hallucinate current market evidence. This chain forces the system to first define what it is trying to answer, then retrieve outside information, then extract evidence, then reason from that evidence, then write and critique the final output. Each step depends on structured data from the previous step.

## Project structure

```text
grok_research_brief_agent/
├── README.md
├── requirements.txt
├── .env.example
├── report.md
├── prompt_design_appendix.md
└── src/
    ├── __init__.py
    ├── main.py
    ├── agent.py
    ├── llm_client.py
    ├── prompts.py
    └── tools.py
```

## Installation

```bash
cd grok_research_brief_agent
python -m venv venv
source venv/bin/activate      # macOS/Linux
# venv\Scripts\activate       # Windows PowerShell
pip install -r requirements.txt
```

## API keys

Create a `.env` file:

```bash
cp .env.example .env
```

Then edit `.env`:

```text
OPENAI_API_KEY=your_openai_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here   # optional but recommended
OPENAI_MODEL=gpt-4o-mini
OPENAI_STREAM=true
```

`OPENAI_API_KEY` is required. `TAVILY_API_KEY` is optional because the project has a DuckDuckGo fallback, but Tavily is recommended for better reliability.
`OPENAI_STREAM` is optional and defaults to streaming. Set it to `false`, or pass `--no-stream`, if you prefer cleaner terminal output.

## Run the agent

### Option 1: command-line query

```bash
python -m src.main --query "Should a student AI startup focus on university admissions chatbots or internal admin automation in India?"
```

To show progress messages but avoid token-by-token output:

```bash
python -m src.main --no-stream --query "Should a student AI startup focus on university admissions chatbots or internal admin automation in India?"
```

### Option 2: interactive mode

```bash
python -m src.main
```

The program prints a preview and writes:

```text
outputs/state_trace.json
outputs/final_report.md
```

## Demo guide

During the live demo, open `outputs/state_trace.json`. It shows each step's input and output.

Useful things to show:

- **Step 3 input:** It receives the Step 1 research plan plus the Step 2 web search results.
- **Step 3 output:** It returns extracted facts with source titles and URLs.
- **Step 4 input:** It receives Step 1 and Step 3, then produces a decision thesis and risks.
- **Step 6:** It critiques and refines the final brief.

## Malformed input test

Try this:

```bash
python -m src.main --query "?????"
```

The chain still runs, but Step 1 should mark the request as invalid or under-specified. Step 2 is skipped, and the later steps explain the lack of evidence instead of pretending to know the answer.

## Tool failure behavior

If Tavily fails, `src/tools.py` catches the error and falls back to DuckDuckGo HTML search. The error is recorded in `state["web_results"]["tool_error"]`. If both searches return nothing, Step 3 receives an empty evidence set and the final report should explicitly state that evidence quality is weak or none.

## Important implementation choices

- No LangChain, LlamaIndex, or agent frameworks are used.
- Each chain step is a separate function in `src/agent.py`.
- All prompts are centralized in `src/prompts.py`.
- OpenAI calls are handled by a small explicit client in `src/llm_client.py`.
- The final output is structured and saved as Markdown.
- The full state is saved as JSON for traceability.
