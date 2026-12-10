"""Model access with structured outputs.

Two backends behind one interface:
  responses  OpenAI Responses API with strict structured outputs (default for OpenAI)
  chat       Chat Completions with a JSON schema, for OpenAI-compatible local servers
             (LM Studio, Ollama, mlx-lm, vLLM). Falls back to schema-in-prompt if the server
             does not support response_format.

The SDK is imported lazily so the deterministic layer, tests and offline evals need neither it nor a key.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import TypeVar

from pydantic import BaseModel

from .models import Usage

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = "gpt-6-luna"


def extract_json(text: str) -> str:
    """Pull the JSON object out of a chat reply (drops reasoning blocks and code fences)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model reply")
    return text[start:end + 1]


def served_model(response, requested: str) -> str:
    """The exact snapshot the provider says it served (e.g. a dated version), not just the name we asked for.

    Recorded per call so a silent model update shows up in reports, the audit log and monitoring.
    """
    served = getattr(response, "model", None)
    return served if isinstance(served, str) and served else f"{requested} (served version not reported)"


class LLM:
    def __init__(self, model: str | None = None, base_url: str | None = None, api: str | None = None):
        from openai import OpenAI  # lazy import

        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL") or None
        key = os.environ.get("OPENAI_API_KEY") or ("not-needed-for-local" if self.base_url else None)
        self.client = OpenAI(base_url=self.base_url, api_key=key)
        self.model = model or os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL
        self.api = api or os.environ.get("RULECHECK_API") or ("chat" if self.base_url else "responses")
        self.label = self.model + (f" @ {self.base_url}" if self.base_url else "")

    def parse(self, instructions: str, content: str, schema: type[T]) -> tuple[T, Usage]:
        start = time.perf_counter()
        if self.api == "responses":
            response = self.client.responses.parse(
                model=self.model, instructions=instructions, input=content, text_format=schema,
            )
            parsed = response.output_parsed
            if parsed is None:
                raise RuntimeError("model returned no parsable output (possibly a refusal)")
            usage = Usage(calls=1, input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
                          output_tokens=getattr(response.usage, "output_tokens", 0) or 0,
                          served={served_model(response, self.model): 1})
        else:
            parsed, usage = self._parse_chat(instructions, content, schema)
        usage.seconds = time.perf_counter() - start
        return parsed, usage

    def _parse_chat(self, instructions: str, content: str, schema: type[T]) -> tuple[T, Usage]:
        messages = [{"role": "system", "content": instructions}, {"role": "user", "content": content}]
        json_schema = schema.model_json_schema()
        try:
            response = self.client.chat.completions.create(
                model=self.model, messages=messages,
                response_format={"type": "json_schema", "json_schema": {"name": schema.__name__, "schema": json_schema}},
            )
        except Exception:  # server without response_format support: put the schema in the prompt instead
            messages[0]["content"] += "\nReply with only one JSON object that matches this JSON schema:\n" + json.dumps(json_schema)
            response = self.client.chat.completions.create(model=self.model, messages=messages)
        parsed = schema.model_validate_json(extract_json(response.choices[0].message.content))
        u = getattr(response, "usage", None)
        return parsed, Usage(calls=1, input_tokens=getattr(u, "prompt_tokens", 0) or 0,
                             output_tokens=getattr(u, "completion_tokens", 0) or 0,
                             served={served_model(response, self.model): 1})


def from_target(target: str) -> LLM:
    """'gpt-6-luna' or 'gpt-oss-120b@http://localhost:1234/v1'."""
    if "@" in target:
        model, base_url = target.split("@", 1)
        return LLM(model=model.strip(), base_url=base_url.strip())
    return LLM(model=target.strip())
