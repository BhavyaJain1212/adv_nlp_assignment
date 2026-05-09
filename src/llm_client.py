"""Thin OpenAI chat-completions client.

This file intentionally avoids LangChain/LlamaIndex/agent frameworks.
Each LLM call is explicit so the assignment evaluator can inspect the chain.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict

import requests


class OpenAIClient:
    """Small wrapper around the OpenAI chat-completions endpoint."""

    def __init__(
        self,
        model: str | None = None,
        timeout: int = 90,
        stream: bool | None = None,
    ) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is missing. Set it in your environment or in a .env file."
            )
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = timeout
        self.stream = _env_flag("OPENAI_STREAM", default=True) if stream is None else stream
        self.base_url = "https://api.openai.com/v1/chat/completions"

    def chat_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1600,
        label: str | None = None,
    ) -> Dict[str, Any]:
        """Call OpenAI and parse the response as JSON.

        The prompts request strict JSON, but LLMs can still wrap output in prose or
        code fences. _extract_json makes the project more demo-safe.
        """
        content = self.chat_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            label=label,
        )
        return _extract_json(content)

    def chat_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1600,
        label: str | None = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if self.stream:
            payload["stream"] = True

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        response = requests.post(
            self.base_url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
            stream=self.stream,
        )
        if not response.ok:
            raise RuntimeError(
                f"OpenAI API request failed with HTTP {response.status_code}: {response.text}"
            )
        if self.stream:
            return self._read_stream(response, label=label)

        data = response.json()
        return data["choices"][0]["message"]["content"]

    def _read_stream(self, response: requests.Response, label: str | None = None) -> str:
        if label:
            print(f"\n--- Streaming {label} ---", flush=True)

        chunks: list[str] = []
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            if not line.startswith("data: "):
                continue

            raw_event = line.removeprefix("data: ").strip()
            if raw_event == "[DONE]":
                break

            event = json.loads(raw_event)
            if "error" in event:
                raise RuntimeError(f"OpenAI stream failed: {event['error']}")

            choices = event.get("choices") or []
            if not choices:
                continue

            content = choices[0].get("delta", {}).get("content")
            if content:
                chunks.append(content)
                print(content, end="", flush=True)

        if label:
            print(f"\n--- Finished {label} ---\n", flush=True)

        return "".join(chunks)


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON object from model output with helpful error messages."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM returned invalid JSON after extraction: {exc}\n{text}")

    raise ValueError(f"LLM did not return a JSON object. Raw output:\n{text}")


def _env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off", ""}
