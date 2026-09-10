"""
PageMind — OpenAI-Compatible AI Provider Adapter.

Implements `BaseAIProvider` for any OpenAI REST API format compatible service:
  - Official OpenAI (gpt-4o-mini, dall-e-3, text-embedding-3-small)
  - OpenRouter (router connecting 100+ open and proprietary models)
  - Local Ollama (`http://localhost:11434/v1`)
  - Any custom endpoint (vLLM, LocalAI, LM Studio)
"""
from __future__ import annotations
import base64
import json
import logging
import re
from pathlib import Path
from typing import Optional

import httpx

from ai_provider import BaseAIProvider

log = logging.getLogger(__name__)


def _extract_json(raw: str) -> dict | list:
    """
    Robust JSON parser extracting structures from raw string responses
    even if wrapped in markdown code blocks or explanatory commentary.
    """
    if not raw or not raw.strip():
        raise ValueError("Empty response")
    text = raw.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    code_block = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if code_block:
        try:
            return json.loads(code_block.group(1).strip())
        except json.JSONDecodeError:
            pass

    first_brace = text.find("{")
    last_brace = text.rfind("}")
    first_bracket = text.find("[")
    last_bracket = text.rfind("]")

    candidates = []
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidates.append(text[first_brace:last_brace + 1])
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        candidates.append(text[first_bracket:last_bracket + 1])

    for candidate in candidates:
        try:
            return json.loads(candidate.strip())
        except json.JSONDecodeError:
            continue

    raise ValueError(f"Could not parse valid JSON from response: {text[:200]}")


class OpenAICompatibleProvider(BaseAIProvider):
    """
    Universal HTTP adapter communicating with OpenAI-compatible chat, embedding, and image APIs.
    """

    _PRESETS = {
        "openai": "https://api.openai.com/v1",
        "openrouter": "https://openrouter.ai/api/v1",
        "ollama": "http://localhost:11434/v1",
    }

    def __init__(
        self,
        api_key: str = "",
        base_url: str | None = None,
        provider: str = "openai",
        text_model: str = "gpt-4o-mini",
        image_model: str = "dall-e-3",
        embedding_model: str = "text-embedding-3-small",
    ):
        self._api_key = api_key
        self._base_url = (base_url or self._PRESETS.get(provider, "")).rstrip("/")
        self._text_model = text_model
        self._image_model = image_model
        self._embedding_model = embedding_model

    def _headers(self) -> dict:
        """Construct standard HTTP authorization and content headers."""
        h = {"Content-Type": "application/json"}
        if self._api_key:
            h["Authorization"] = f"Bearer {self._api_key}"
        return h

    async def _post(self, path: str, payload: dict, timeout: float = 60) -> dict:
        """Execute async POST request to the configured base URL."""
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{self._base_url}{path}",
                json=payload,
                headers=self._headers(),
            )
            if resp.status_code != 200:
                raise RuntimeError(f"API error {resp.status_code}: {resp.text[:500]}")
            return resp.json()

    async def generate_text(self, prompt: str, system: str = "") -> str:
        """Generate text completion using /chat/completions."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        data = await self._post("/chat/completions", {
            "model": self._text_model,
            "messages": messages,
            "temperature": 0.7,
        })
        return data["choices"][0]["message"]["content"].strip()

    async def generate_json(self, prompt: str, system: str = "") -> dict | list:
        """Generate and parse structured JSON output."""
        text = await self.generate_text(prompt, system)
        return _extract_json(text)

    async def generate_image(self, prompt: str, output_path: str) -> str:
        """Generate image via /images/generations (DALL-E 3)."""
        data = await self._post("/images/generations", {
            "model": self._image_model,
            "prompt": prompt,
            "n": 1,
            "size": "1024x1024",
            "response_format": "b64_json",
        }, timeout=120)

        b64 = data["data"][0]["b64_json"]
        image_bytes = base64.b64decode(b64)

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(image_bytes)
        return output_path

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate vector embedding via /embeddings."""
        data = await self._post("/embeddings", {
            "model": self._embedding_model,
            "input": text,
        })
        return data["data"][0]["embedding"]

    async def chat(self, messages: list[dict], system: str = "") -> str:
        """Perform conversational chat completion."""
        api_messages = []
        if system:
            api_messages.append({"role": "system", "content": system})
        for m in messages:
            api_messages.append({
                "role": m.get("role", "user"),
                "content": m.get("content", ""),
            })

        data = await self._post("/chat/completions", {
            "model": self._text_model,
            "messages": api_messages,
            "temperature": 0.7,
        })
        return data["choices"][0]["message"]["content"].strip()
