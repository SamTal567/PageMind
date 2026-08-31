"""
PageMind — Abstract AI Provider Interface.

This module defines the polymorphic contract `BaseAIProvider` implemented by all AI adapters
(Gemini, OpenAI, OpenRouter, Ollama, etc.).

By funneling all AI capabilities (structured extraction, dictionary definitions,
linguistic quizzes, RAG chat, and visual generation) through this interface,
the application maintains complete decoupling from specific model APIs and vendor SDKs.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any


class BaseAIProvider(ABC):
    """
    Abstract base class establishing the required interface for all AI model providers.
    """

    @abstractmethod
    async def generate_text(self, prompt: str, system: str = "") -> str:
        """
        Generate a plain-text completion for a user prompt.

        Args:
            prompt: The main user instructions or query.
            system: Optional system prompt setting behavioral guidelines or personality.

        Returns:
            str: Trimmed text completion from the model.
        """
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, system: str = "") -> dict | list:
        """
        Generate structured JSON output validated and parsed into Python dict/list.

        Args:
            prompt: The instruction prompt specifying the desired JSON schema.
            system: Optional system prompt enforcing format constraints.

        Returns:
            dict | list: Parsed Python dictionary or list.
        """
        ...

    @abstractmethod
    async def generate_image(self, prompt: str, output_path: str) -> str:
        """
        Generate an image asset from a text prompt and save it to disk.

        Args:
            prompt: Visual description and stylistic prompt.
            output_path: Local filesystem path where the generated image must be saved.

        Returns:
            str: The saved file path.
        """
        ...

    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """
        Generate a dense vector embedding representation of the given text passage.

        Args:
            text: Input text string (truncated if necessary).

        Returns:
            list[float]: Vector of float values representing semantic embedding coordinates.
        """
        ...

    @abstractmethod
    async def chat(self, messages: list[dict], system: str = "") -> str:
        """
        Execute a multi-turn conversation with chat history context.

        Args:
            messages: Chronological conversation turns: `[{'role': 'user'|'assistant', 'content': '...'}]`.
            system: Optional system instructions guiding the persona and RAG grounding.

        Returns:
            str: The assistant's text response.
        """
        ...
