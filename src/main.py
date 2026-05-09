from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from .agent import run_agent


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the OpenAI multi-step research brief agent.")
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Research question or task. If omitted, you will be prompted interactively.",
    )
    parser.add_argument("--output-dir", type=str, default="outputs", help="Directory for state trace and final report.")
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Disable token streaming from OpenAI and wait for each full response.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Hide step-by-step progress logs.",
    )
    args = parser.parse_args()

    user_request = args.query or input("Enter your research request: ").strip()
    if not user_request:
        raise SystemExit("No input provided. Please pass --query or type a request.")

    state = run_agent(
        user_request,
        output_dir=args.output_dir,
        verbose=not args.quiet,
        stream=not args.no_stream,
    )
    print("\n=== Chain completed ===")
    print(f"Steps executed: {len(state.get('steps', []))}")
    print(f"State trace: {Path(args.output_dir) / 'state_trace.json'}")
    print(f"Final report: {Path(args.output_dir) / 'final_report.md'}")

    if state.get("final"):
        print("\n=== Final Report Preview ===\n")
        print(state["final"].get("final_markdown_report", "No final report generated."))
    else:
        print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
