"""
PageMind — AI Provider Registry.

Manages which AI provider is active (Gemini, OpenAI, OpenRouter, Ollama, etc.)
and provides a single `get_provider()` entry point used by all AI features.
"""
from __future__ import annotations
import os
import logging
from typing import Optional

from ai_provider import BaseAIProvider
from ai_provider.gemini_provider import GeminiProvider
from ai_provider.openai_provider import OpenAICompatibleProvider

log = logging.getLogger(__name__)

# Global active provider instance
_active_provider: Optional[BaseAIProvider] = None

# Current config (persisted in DB, loaded at startup)
_config: dict = {}


def _build_provider(cfg: dict) -> BaseAIProvider:
    """Instantiate a provider from a config dict."""
    provider_type = cfg.get("provider", "gemini")

    if provider_type == "gemini":
        return GeminiProvider(
            api_key=cfg.get("api_key") or os.environ.get("GEMINI_API_KEY", ""),
            text_model=cfg.get("text_model", "gemini-2.0-flash"),
            image_model=cfg.get("image_model", "gemini-2.0-flash-preview-image-generation"),
        )
    else:
        # OpenAI, OpenRouter, Ollama, or custom
        return OpenAICompatibleProvider(
            api_key=cfg.get("api_key", ""),
            base_url=cfg.get("base_url"),
            provider=provider_type,
            text_model=cfg.get("text_model", "gpt-4o-mini"),
            image_model=cfg.get("image_model", "dall-e-3"),
            embedding_model=cfg.get("embedding_model", "text-embedding-3-small"),
        )


def get_provider() -> BaseAIProvider:
    """Return the currently active AI provider. Initializes default if needed."""
    global _active_provider, _config
    if _active_provider is None:
        if os.environ.get("OPENAI_API_KEY"):
            _config = {
                "provider": "openai",
                "api_key": os.environ["OPENAI_API_KEY"],
                "text_model": os.environ.get("OPENAI_TEXT_MODEL", "gpt-4o-mini"),
                "image_model": "dall-e-3",
                "embedding_model": os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            }
            _active_provider = _build_provider(_config)
            log.info("AI Provider initialized: OpenAI (%s)", os.environ.get("OPENAI_TEXT_MODEL", "gpt-4o-mini"))
        elif os.environ.get("GEMINI_API_KEY"):
            _config = {
                "provider": "gemini",
                "api_key": os.environ["GEMINI_API_KEY"],
                "text_model": "gemini-2.0-flash",
                "image_model": "gemini-2.0-flash-preview-image-generation",
                "embedding_model": "text-embedding-004",
            }
            _active_provider = _build_provider(_config)
            log.info("AI Provider initialized: Gemini (default)")
        else:
            # Fall back to Ollama local
            _config = {
                "provider": "ollama",
                "base_url": "http://localhost:11434/v1",
                "text_model": "llama3.2",
                "image_model": "",
                "embedding_model": "nomic-embed-text",
            }
            _active_provider = _build_provider(_config)
            log.info("AI Provider initialized: Ollama local (default fallback)")
    return _active_provider


def set_provider(cfg: dict) -> BaseAIProvider:
    """Switch the active AI provider. Called from settings endpoint."""
    global _active_provider, _config
    _config = cfg
    _active_provider = _build_provider(cfg)
    log.info("AI Provider switched to: %s (model: %s)",
             cfg.get("provider"), cfg.get("text_model"))
    return _active_provider


def get_config() -> dict:
    """Return current provider config."""
    get_provider()  # Ensure initialized
    return _config.copy()


def get_provider_info() -> dict:
    """Return safe metadata about the active provider for API responses."""
    cfg = get_config()
    return {
        "provider": cfg.get("provider", "unknown"),
        "text_model": cfg.get("text_model", "unknown"),
        "image_model": cfg.get("image_model", "unknown"),
        "embedding_model": cfg.get("embedding_model", "unknown"),
        "has_api_key": bool(cfg.get("api_key")),
        "base_url": cfg.get("base_url"),
    }

