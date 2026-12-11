"""LLM provider abstraction. LLM_PROVIDER=none keeps the platform fully deterministic
(template Text2Cypher + extractive answers); anthropic / openai / ollama enable generation."""

from __future__ import annotations

import os
from typing import Protocol

import httpx


class LLM(Protocol):
    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> str: ...


class NoLLM:
    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> str:
        raise RuntimeError("no LLM configured (LLM_PROVIDER=none)")


class AnthropicLLM:
    def __init__(self, model: str):
        import anthropic

        self.client, self.model = anthropic.Anthropic(), model

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> str:
        msg = self.client.messages.create(model=self.model, max_tokens=max_tokens, system=system,
                                          messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class OpenAILLM:
    def __init__(self, model: str):
        from openai import OpenAI

        self.client, self.model = OpenAI(), model

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> str:
        r = self.client.chat.completions.create(
            model=self.model, max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
        return r.choices[0].message.content or ""


class OllamaLLM:
    def __init__(self, model: str, host: str | None = None, json_mode: bool = False):
        self.model, self.json_mode = model, json_mode
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> str:
        body = {"model": self.model, "stream": False,
                "options": {"num_predict": max_tokens, "temperature": 0, "seed": 7},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if self.json_mode:
            body["format"] = "json"
        r = httpx.post(f"{self.host}/api/chat", timeout=300, json=body)
        r.raise_for_status()
        return r.json()["message"]["content"]


def get_llm(provider: str, model: str) -> LLM:
    return {"none": lambda: NoLLM(), "anthropic": lambda: AnthropicLLM(model),
            "openai": lambda: OpenAILLM(model), "ollama": lambda: OllamaLLM(model)}[provider]()


def strip_code_fence(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0]
    return t.strip()
