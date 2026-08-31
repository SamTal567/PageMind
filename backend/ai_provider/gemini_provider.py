"""
PageMind — Google Gemini AI Provider Adapter.

Implements `BaseAIProvider` using the official `google-genai` Python SDK (v1+).
Features:
  - Text & Reasoning: `gemini-2.0-flash`
  - Structured JSON Output: `response_mime_type="application/json"` with robust markdown fence & boundary stripping.
  - Native Image Generation: `gemini-2.0-flash-preview-image-generation`
  - Text Embeddings: `text-embedding-004`
"""
from __future__ import annotations
import base64
import json
import logging
import os
import re
from pathlib import Path

from google import genai
from google.genai import types as genai_types

from ai_provider import BaseAIProvider

log = logging.getLogger(__name__)


def _extract_json(raw: str) -> dict | list:
    """
    Robust multi-stage JSON extractor:
      1. Direct JSON decode.
      2. Markdown code fence extraction (```json ... ```).
      3. Outermost brace/bracket boundary extraction ({...} or [...]).
    """
    if not raw or not raw.strip():
        raise ValueError("Empty response from Gemini")
    text = raw.strip()

    # Attempt 1: Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Attempt 2: Extract from markdown code fences
    code_block = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if code_block:
        try:
            return json.loads(code_block.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Attempt 3: Find outermost JSON boundaries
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

    raise ValueError(f"Could not parse valid JSON from Gemini response: {text[:200]}")


class GeminiProvider(BaseAIProvider):
    """
    Adapter integrating the Google GenAI SDK into the PageMind provider interface.
    """

    def __init__(self, api_key: str | None = None,
                 text_model: str = "gemini-2.0-flash",
                 image_model: str = "gemini-2.0-flash-preview-image-generation"):
        key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self._client = genai.Client(api_key=key)
        self._text_model = text_model
        self._image_model = image_model

    async def generate_text(self, prompt: str, system: str = "") -> str:
        """Generate text completion via Gemini."""
        config = genai_types.GenerateContentConfig(system_instruction=system) if system else None
        response = await self._client.aio.models.generate_content(
            model=self._text_model, contents=prompt, config=config,
        )
        if not response.text:
            raise RuntimeError("Gemini returned empty response")
        return response.text.strip()

    async def generate_json(self, prompt: str, system: str = "") -> dict | list:
        """Generate structured JSON with safety thresholds configured."""
        config = genai_types.GenerateContentConfig(
            system_instruction=system if system else None,
            response_mime_type="application/json",
            safety_settings=[
                genai_types.SafetySetting(category="HARM_CATEGORY_HARASSMENT", threshold="BLOCK_NONE"),
                genai_types.SafetySetting(category="HARM_CATEGORY_HATE_SPEECH", threshold="BLOCK_NONE"),
                genai_types.SafetySetting(category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold="BLOCK_NONE"),
                genai_types.SafetySetting(category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold="BLOCK_NONE"),
            ]
        )
        response = await self._client.aio.models.generate_content(
            model=self._text_model, contents=prompt, config=config,
        )
        try:
            text = response.text
        except ValueError:
            raise RuntimeError("Gemini response was blocked by safety settings")
            
        if not text:
            raise RuntimeError("Gemini returned empty response")
        return _extract_json(text)

    async def generate_image(self, prompt: str, output_path: str) -> str:
        """Generate image using Gemini's native image generation capability."""
        try:
            response = await self._client.aio.models.generate_content(
                model=self._image_model,
                contents=f"Generate this image: {prompt}",
                config=genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )
        except Exception as e:
            log.error("Gemini image generation failed: %s", e)
            raise RuntimeError(f"Image generation failed: {e}")

        image_bytes = None
        if response.candidates and response.candidates[0].content and response.candidates[0].content.parts:
            for part in response.candidates[0].content.parts:
                if hasattr(part, 'inline_data') and part.inline_data and \
                   part.inline_data.mime_type and part.inline_data.mime_type.startswith("image/"):
                    image_bytes = part.inline_data.data
                    break

        if not image_bytes:
            raise RuntimeError("Gemini did not return an image")

        if isinstance(image_bytes, str):
            image_bytes = base64.b64decode(image_bytes)

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(image_bytes)
        return output_path

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate text embeddings using Google text-embedding-004."""
        response = await self._client.aio.models.embed_content(
            model="text-embedding-004",
            contents=text,
        )
        return list(response.embeddings[0].values)

    async def chat(self, messages: list[dict], system: str = "") -> str:
        """Perform multi-turn conversational chat with history."""
        contents = []
        for m in messages:
            role = "model" if m["role"] == "assistant" else m["role"]
            contents.append(
                genai_types.Content(
                    role=role,
                    parts=[genai_types.Part(text=m["content"])],
                )
            )
        config = genai_types.GenerateContentConfig(system_instruction=system) if system else None
        response = await self._client.aio.models.generate_content(
            model=self._text_model, contents=contents, config=config,
        )
        if not response.text:
            raise RuntimeError("Empty response from Gemini chat")
        return response.text.strip()
