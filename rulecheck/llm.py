"""Thin wrapper around the OpenAI Responses API with structured outputs.

Imported lazily so the deterministic layer, tests and offline evals run without the SDK or a key.
"""
from __future__ import annotations

import os
import time
from typing import TypeVar

from pydantic import BaseModel

from .models import Usage

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = "gpt-5-mini"


class LLM:
    def __init__(self, model: str | None = None):
        from openai import OpenAI  # lazy import

        self.client = OpenAI()
        self.model = model or os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL

    def parse(self, instructions: str, content: str, schema: type[T]) -> tuple[T, Usage]:
        start = time.perf_counter()
        response = self.client.responses.parse(
            model=self.model,
            instructions=instructions,
            input=content,
            text_format=schema,
        )
        usage = Usage(
            calls=1,
            input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
            output_tokens=getattr(response.usage, "output_tokens", 0) or 0,
            seconds=time.perf_counter() - start,
        )
        parsed = response.output_parsed
        if parsed is None:
            raise RuntimeError("Model returned no parsable output (possibly a refusal)")
        return parsed, usage
