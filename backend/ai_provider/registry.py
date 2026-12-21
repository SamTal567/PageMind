"""
PageMind — AI Provider Registry & Runtime Switcher.

This module acts as the single point of truth for AI provider instantiation and lifecycle management.
Key features:
  1. **Singleton Management**: Maintains the active `_active_provider` instance globally.
  2. **Zero-Downtime Hot-Swapping**: Allows switching between Gemini, OpenAI, OpenRouter, and Ollama
     at runtime via `set_provider(cfg)`.
  3. **Auto-Discovery Fallbacks**: Inspects environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY`)
     on startup, falling back gracefully to local Ollama (`localhost:11434`) if no cloud API keys exist.
"""
from __future__ import annotations
import os
import logging
from typing import Optional

from ai_provider import BaseAIProvider
from ai_provider.gemini_provider import GeminiProvider
from ai_provider.openai_provider import OpenAICompatibleProvider

log = logging.getLogger(__name__)

# Global singleton instance of the active provider
_active_provider: Optional[BaseAIProvider] = None

# Active provider configuration dictionary
_config: dict = {}


def _build_provider(cfg: dict) -> BaseAIProvider:
    """
    Factory function: Instantiate the corresponding adapter class based on the configuration dictionary.

    Args:
        cfg: Configuration containing `provider`, `api_key`, `text_model`, `base_url`, etc.

    Returns:
        BaseAIProvider: Configured adapter instance.
    """
    provider_type = cfg.get("provider", "gemini")

    if provider_type == "gemini":
        return GeminiProvider(
            api_key=cfg.get("api_key") or os.environ.get("GEMINI_API_KEY", ""),
            text_model=cfg.get("text_model", "gemini-2.0-flash"),
            image_model=cfg.get("image_model", "gemini-2.0-flash-preview-image-generation"),
        )
    else:
        # OpenAI, OpenRouter, Ollama, or Custom OpenAI-compatible endpoints
        return OpenAICompatibleProvider(
            api_key=cfg.get("api_key", ""),
            base_url=cfg.get("base_url"),
            provider=provider_type,
            text_model=cfg.get("text_model", "gpt-4o-mini"),
            image_model=cfg.get("image_model", "dall-e-3"),
            embedding_model=cfg.get("embedding_model", "text-embedding-3-small"),
        )


def get_provider() -> BaseAIProvider:
    """
    Retrieve the currently active AI provider singleton.
    If no provider has been explicitly initialized, automatically checks environment keys
    in priority order (OpenAI -> Gemini -> Local Ollama).

    Returns:
        BaseAIProvider: Active provider instance ready for method calls.
    """
    global _active_provider, _config
    if _active_provider is None:
        if os.getenv("PAGEMIND_TEXT_PROVIDER") == "sarvam":
            _config = {
                "provider": "sarvam", "api_key": os.getenv("SARVAM_API_KEY", ""),
                "base_url": "https://api.sarvam.ai/v2",
                "text_model": os.getenv("SARVAM_TEXT_MODEL", "sarvam-105b-conversations"),
                "image_model": "", "embedding_model": "",
            }
            _active_provider = _build_provider(_config)
        elif os.environ.get("OPENAI_API_KEY"):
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
            # Fall back to local offline Ollama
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
    """
    Dynamically switch or reconfigure the active AI provider at runtime.
    Called directly by the POST /settings/ai endpoint.

    Args:
        cfg: New configuration dictionary.

    Returns:
        BaseAIProvider: Newly instantiated provider.
    """
    global _active_provider, _config
    _config = cfg
    _active_provider = _build_provider(cfg)
    log.info("AI Provider switched to: %s (model: %s)",
             cfg.get("provider"), cfg.get("text_model"))
    return _active_provider


def get_config() -> dict:
    """
    Return a copy of the active provider's configuration dictionary.
    """
    get_provider()  # Ensure initialized
    return _config.copy()


def get_provider_info() -> dict:
    """
    Return safe metadata about the active provider for frontend display (masking secret keys).
    """
    cfg = get_config()
    return {
        "provider": cfg.get("provider", "unknown"),
        "text_model": cfg.get("text_model", "unknown"),
        "image_model": cfg.get("image_model", "unknown"),
        "embedding_model": cfg.get("embedding_model", "unknown"),
        "has_api_key": bool(cfg.get("api_key")),
        "base_url": cfg.get("base_url"),
    }
