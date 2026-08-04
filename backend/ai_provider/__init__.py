"""
PageMind — Abstract AI Provider Interface.

All AI features (word definitions, quizzes, chat, visualization, embeddings)
go through this abstraction so users can switch between Gemini, OpenAI,
OpenRouter, Ollama, or any OpenAI-compatible endpoint.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional


class BaseAIProvider(ABC):
    """Base class all AI providers must implement."""

    @abstractmethod
    async def generate_text(self, prompt: str, system: str = "") -> str:
        """Generate a text completion. Returns plain text."""
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, system: str = "") -> dict | list:
        """Generate a structured JSON response. Returns parsed JSON."""
        ...

    @abstractmethod
    async def generate_image(self, prompt: str, output_path: str) -> str:
        """Generate an image from a text prompt. Returns path to saved file."""
        ...

    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """Generate a vector embedding for text. Returns float list."""
        ...

    @abstractmethod
    async def chat(self, messages: list[dict], system: str = "") -> str:
        """Multi-turn chat. messages = [{"role": "user"|"assistant", "content": "..."}]"""
        ...
