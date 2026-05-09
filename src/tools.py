"""External tool functions used by the agent chain."""

from __future__ import annotations

import os
from typing import Any, Dict, List
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup


def web_search(query: str, max_results: int = 5) -> Dict[str, Any]:
    """Search the web and return structured results.

    Primary tool: Tavily Search API when TAVILY_API_KEY exists.
    Fallback tool: DuckDuckGo HTML search. This keeps the demo runnable even if
    the Tavily key is unavailable, while still satisfying the external-tool step.
    """
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            return _tavily_search(query, max_results=max_results, api_key=tavily_key)
        except Exception as exc:  # noqa: BLE001 - surfaced in state for demo
            fallback = _duckduckgo_search(query, max_results=max_results)
            fallback["tool_error"] = f"Tavily failed, used DuckDuckGo fallback: {exc}"
            return fallback

    return _duckduckgo_search(query, max_results=max_results)


def _tavily_search(query: str, max_results: int, api_key: str) -> Dict[str, Any]:
    response = requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "query": query,
            "topic": "general",
            "search_depth": "basic",
            "max_results": max_results,
            "include_answer": True,
            "include_raw_content": False,
        },
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    results: List[Dict[str, str]] = []
    for item in data.get("results", [])[:max_results]:
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
            }
        )
    return {
        "tool": "tavily_search",
        "query": query,
        "answer": data.get("answer", ""),
        "results": results,
        "tool_error": None,
    }


def _duckduckgo_search(query: str, max_results: int) -> Dict[str, Any]:
    url = f"https://duckduckgo.com/html/?q={quote_plus(query)}"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results: List[Dict[str, str]] = []
    for result in soup.select(".result")[:max_results]:
        title_tag = result.select_one(".result__a")
        snippet_tag = result.select_one(".result__snippet")
        if not title_tag:
            continue
        results.append(
            {
                "title": title_tag.get_text(" ", strip=True),
                "url": title_tag.get("href", ""),
                "content": snippet_tag.get_text(" ", strip=True) if snippet_tag else "",
            }
        )
    return {
        "tool": "duckduckgo_html_search",
        "query": query,
        "answer": "",
        "results": results,
        "tool_error": None if results else "No search results returned.",
    }
