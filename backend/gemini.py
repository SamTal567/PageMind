"""
PageMind — Gemini API wrappers using google-genai SDK (v1+).
  Text:  gemini-2.0-flash
  Image: gemini-2.0-flash-preview-image-generation (native image gen)
"""
from __future__ import annotations
import os
import json
import re
import logging
from pathlib import Path

from google import genai
from google.genai import types as genai_types

log = logging.getLogger(__name__)

_gemini_key = os.environ.get("GEMINI_API_KEY", "")
_client = genai.Client(api_key=_gemini_key) if _gemini_key else None

_TEXT_MODEL = "gemini-2.0-flash"
_IMAGE_GEN_MODEL = "gemini-2.0-flash-preview-image-generation"


def _extract_json(raw: str) -> dict | list:
    """Robustly extract JSON from Gemini's response, stripping markdown fences."""
    if not raw:
        raise ValueError("Empty response from Gemini")
    text = raw.strip()
    # Strip markdown code fences (```json ... ```, ``` ... ```, etc.)
    text = re.sub(r"^```(?:json)?\s*\n?", "", text)
    text = re.sub(r"\n?\s*```$", "", text)
    return json.loads(text)


# ─── Visualization ────────────────────────────────────────────────────────────

_VIS_PROMPTS = {
    "scene": (
        "You are a cinematic image prompt engineer for a novel reader. "
        "Given a passage from a book, write a detailed image generation prompt that depicts the SCENE described. "
        "Focus on: physical setting, time of day, weather, architecture or natural elements, lighting quality, and atmosphere. "
        "Style: painterly, cinematic, detailed. "
        "Do NOT include text, words, or characters unless essential. "
        "Return only the prompt, no explanation."
    ),
    "character": (
        "You are a character portrait artist prompt engineer. "
        "Given a passage from a novel, write a detailed image generation prompt depicting the CHARACTER described or mentioned. "
        "Focus on: physical appearance, expression, clothing, era, and emotional state. "
        "Style: painterly, literary, detailed portrait. "
        "Return only the prompt, no explanation."
    ),
    "mood": (
        "You are an abstract mood visualizer. "
        "Given a passage, create an image prompt that captures the EMOTIONAL TONE using color, light, and atmosphere only. "
        "No characters or identifiable settings — pure mood through color and light. "
        "Style: abstract, painterly. Return only the prompt, no explanation."
    ),
    "abstract": (
        "You are a surrealist art director. "
        "Given a passage from a novel, create a surreal / artistic image prompt that captures the vibe and themes. "
        "Go beyond literal — use metaphor, symbolism, and visual poetry. "
        "Style: surrealist, artistic. Return only the prompt, no explanation."
    ),
}


async def build_image_prompt(selected_text: str, mode: str) -> str:
    """Call Gemini Flash to turn selected book text into an Imagen prompt."""
    system = _VIS_PROMPTS.get(mode, _VIS_PROMPTS["scene"])
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=selected_text,
        config=genai_types.GenerateContentConfig(system_instruction=system),
    )
    if not response.text:
        raise RuntimeError("Gemini returned empty response (possibly blocked by safety filters)")
    return response.text.strip()


async def generate_image(prompt: str, output_path: str) -> str:
    """
    Generate an image using Gemini's native image generation.
    Uses gemini-2.0-flash-preview-image-generation with response_modalities=["IMAGE"].
    """
    import base64

    try:
        response = await _client.aio.models.generate_content(
            model=_IMAGE_GEN_MODEL,
            contents=f"Generate this image: {prompt}",
            config=genai_types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
            ),
        )
    except Exception as e:
        log.error("Image generation API call failed: %s", e)
        raise RuntimeError(f"Image generation failed: {e}")

    # Extract image bytes from the response parts
    image_bytes = None
    if response.candidates and response.candidates[0].content and response.candidates[0].content.parts:
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'inline_data') and part.inline_data and \
               part.inline_data.mime_type and part.inline_data.mime_type.startswith("image/"):
                image_bytes = part.inline_data.data
                break

    if not image_bytes:
        raise RuntimeError("Gemini did not return an image — the model may not support image generation for your API key")

    # Decode if base64-encoded string
    if isinstance(image_bytes, str):
        image_bytes = base64.b64decode(image_bytes)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(image_bytes)
    return output_path


# ─── Auto-Suggest Visual Paragraphs ──────────────────────────────────────

_SUGGEST_VIS_SYSTEM = (
    "You are a visual scene analyst for a novel reading app. "
    "Given chapter text split into numbered paragraphs, pick the 2-3 paragraphs that would "
    "create the most vivid, cinematic images. Choose paragraphs that describe: "
    "settings, landscapes, dramatic moments, character appearances, or emotionally charged scenes. "
    "Skip dialogue-only paragraphs and short transitions. "
    'Return ONLY valid JSON: {"picks": [{"index": 0, "reason": "brief reason"}]}. '
    "Use the paragraph index numbers as given. Return ONLY valid JSON, no markdown."
)


async def suggest_visual_paragraphs(paragraphs: list[str]) -> list[dict]:
    """Pick the 2-3 most visually rich paragraphs from a chapter."""
    numbered = "\n\n".join(
        f"[{i}] {p[:300]}" for i, p in enumerate(paragraphs) if len(p.strip()) > 40
    )
    if not numbered:
        return []
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=numbered[:6000],
        config=genai_types.GenerateContentConfig(system_instruction=_SUGGEST_VIS_SYSTEM),
    )
    if not response.text:
        raise RuntimeError("Empty response from Gemini for visual suggestions")
    data = _extract_json(response.text)
    return data.get("picks", []) if isinstance(data, dict) else []


# ─── Word Definition ──────────────────────────────────────────────────────────

_WORD_DEF_SYSTEM = (
    "Return ONLY valid JSON (no markdown). "
    "Given a word and the sentence it appears in from a novel, return:\n"
    '{"definition": "...", "part_of_speech": "...", '
    '"book_usage": "brief note on how it\'s used in this sentence", '
    '"examples": ["example 1", "example 2"]}'
)


async def define_word(word: str, sentence: str) -> dict:
    prompt = f'Word: "{word}"\nSentence: "{sentence}"'
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=prompt,
        config=genai_types.GenerateContentConfig(system_instruction=_WORD_DEF_SYSTEM),
    )
    if not response.text:
        raise RuntimeError("Empty response from Gemini for word definition")
    return _extract_json(response.text)


# ─── Quiz Generation ──────────────────────────────────────────────────────────

_QUIZ_SYSTEM = (
    "You are an educational quiz generator for a literary reading app. "
    "Given a chapter text and a list of vocabulary words, generate 5-7 quiz questions as JSON. "
    'Format: {"questions": [{"question": "...", "type": "mcq|fill|context", '
    '"options": ["A","B","C","D"] or null, "answer": "..."}]}. '
    "Include 2-3 vocabulary MCQs, 2 fill-in-the-blank, 1-2 phrase-in-context. "
    "Return ONLY valid JSON, no markdown."
)


async def generate_quiz(chapter_text: str, vocab_words: list[str]) -> dict:
    words_str = ", ".join(vocab_words) if vocab_words else "none"
    prompt = f"Vocabulary words: {words_str}\n\nChapter text (excerpt):\n{chapter_text[:4000]}"
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=prompt,
        config=genai_types.GenerateContentConfig(system_instruction=_QUIZ_SYSTEM),
    )
    if not response.text:
        raise RuntimeError("Empty response from Gemini for quiz generation")
    return _extract_json(response.text)


# ─── Slang Scanner ────────────────────────────────────────────────────────────

_SLANG_SYSTEM = (
    "You are a cultural language expert for a literary reading app. "
    "Given a chapter text, find all slang, idioms, colloquialisms, and culturally-loaded phrases. "
    "For each, return JSON: "
    '{"phrases": [{"phrase": "...", "literal_meaning": "...", "actual_meaning": "...", '
    '"examples": ["text message example", "spoken conversation example", "semi-formal example"]}]}. '
    "Return ONLY valid JSON, no markdown. Focus on phrases a non-native speaker would find confusing."
)


async def scan_slang(chapter_text: str) -> dict:
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=chapter_text[:4000],
        config=genai_types.GenerateContentConfig(system_instruction=_SLANG_SYSTEM),
    )
    if not response.text:
        raise RuntimeError("Empty response from Gemini for slang scan")
    return _extract_json(response.text)


# ─── Chatbot ──────────────────────────────────────────────────────────────────

def build_chat_system_prompt(book_title: str, author: str,
                              chapter_num: int, chapter_title: str) -> str:
    return (
        f'You are a reading companion for PageMind. '
        f'The user is currently reading "{book_title}" by {author}. '
        f'They are on chapter {chapter_num}: "{chapter_title}". '
        "You have access to their highlights, notes, and word deck for this book. "
        "Help them understand the book, explain words and phrases, answer questions about "
        "characters and plot, and use your tools to export content to Notion or set reading "
        "goals in their calendar. Be warm, concise, and focused on making reading more enriching. "
        "Never spoil future chapters."
    )


async def chat(messages: list[dict], system_prompt: str) -> str:
    """
    messages: list of {"role": "user"|"model", "parts": ["text"]}
    Returns the assistant text reply.
    """
    contents = [
        genai_types.Content(
            role=m["role"],
            parts=[genai_types.Part(text=m["parts"][0])],
        )
        for m in messages
    ]
    response = await _client.aio.models.generate_content(
        model=_TEXT_MODEL,
        contents=contents,
        config=genai_types.GenerateContentConfig(system_instruction=system_prompt),
    )
    if not response.text:
        raise RuntimeError("Empty response from Gemini chat")
    return response.text.strip()
