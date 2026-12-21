"""Selected-passage illustration through an explicitly enabled fal renderer."""
from __future__ import annotations
import os
import re
import json
import uuid
import logging
import httpx
import aiosqlite
import asyncio
from typing import Optional, List, Dict, Any

from ai_provider.registry import get_provider
import db as database

log = logging.getLogger(__name__)

# Filesystem storage directory for generated scene imagery
STORAGE_IMAGES_DIR = os.path.abspath(os.path.join(os.getenv("STORAGE_PATH", "./storage"), "images"))

# Concurrency lock ensuring identical passages are not generated in duplicate parallel tasks
_image_gen_lock = asyncio.Lock()


def check_renderer():
    if os.getenv("PAGEMIND_IMAGE_PROVIDER") != "fal" or not os.getenv("FAL_KEY"):
        raise ValueError("Illustrations are off. Configure PAGEMIND_IMAGE_PROVIDER=fal and FAL_KEY.")


async def generate_scene_image(prompt: str, filename_prefix: str = "visual", mode: str = "scene") -> str:
    """Only contact the explicitly selected renderer. Never substitute stock art."""
    check_renderer()
    os.makedirs(STORAGE_IMAGES_DIR, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.jpg"
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post("https://fal.run/fal-ai/flux/schnell",
            headers={"Authorization": "Key " + os.environ["FAL_KEY"]},
            json={"prompt": prompt, "image_size": "square_hd", "num_images": 1, "output_format": "jpeg"})
        response.raise_for_status()
        image = await client.get(response.json()["images"][0]["url"])
        image.raise_for_status()
        if not image.content.startswith(bytes.fromhex("ffd8")):
            raise ValueError("Renderer did not return a JPEG")
        with open(os.path.join(STORAGE_IMAGES_DIR, filename), "wb") as output:
            output.write(image.content)
    return f"/storage/images/{filename}"


generate_flux_image = generate_scene_image


async def create_scene_prompt(db: aiosqlite.Connection, book_id: int,
                              selected_text: str, para_hash: str,
                              mode: str = "scene") -> str:
    """Build a prompt from the selected passage only."""
    book_info = await database.get_book(db, book_id)
    book_title = book_info.get("title", "Unknown Book") if book_info else ""

    system_prompt = (
        f"You are a master visual art director for the book '{book_title}'. "
        "Your task is to generate a detailed, cinematic image generation prompt for the FLUX AI image model based on a book passage.\n\n"
        "Follow these rules for the prompt:\n"
        "- High-resolution, cinematic lighting, rich texture, evocative atmospheric mood.\n"
        "- Do NOT include words like 'photorealistic' or 'masterpiece'. Use concrete medium terms e.g., 'digital painting, chiaroscuro lighting, intricate details, 35mm photograph, soft volumetric fog'.\n"
        "- Keep the output concise (under 80 words) and ready as a single FLUX prompt string.\n"
        "- Focus strictly on visual elements: subject, composition, lighting, color palette, setting."
    )

    mode_instructions = {
        "scene": "Focus on environmental atmosphere, landscape/room architecture, lighting, and spatial scene layout.",
        "character": "Focus on a vivid portrait of the character, facial expression, clothing attire, hair, and eye detail.",
        "mood": "Focus on emotional atmosphere, impressionistic color palette, lighting contrast, and texture.",
        "abstract": "Show the meaning of the word or idiom in a memorable everyday scene without written labels."
    }

    user_prompt = (
        f"Mode: {mode.upper()} ({mode_instructions.get(mode, 'scene')})\n\n"
        f"Selected Passage:\n\"{selected_text}\"\n\n"
        "Generate ONLY the final image prompt text string for FLUX."
    )

    provider = get_provider()
    image_prompt = await provider.generate_text(prompt=user_prompt, system=system_prompt)
    return image_prompt.strip().strip('"')


def _extract_character_entity_name(text: str) -> str:
    """
    Extract a character proper noun from passage text, filtering out standard introductory stopwords.
    """
    stopwords = {"The", "A", "An", "He", "She", "It", "They", "We", "You", "In", "On", "At", "By", "For", "With", "Suddenly", "Then", "There", "When", "As", "If", "But", "And", "Or"}
    words = re.findall(r'\b[A-Z][a-z]+\b', text)
    filtered = [w for w in words if w not in stopwords and not w.startswith(("Chapter", "Part", "Section"))]
    if not filtered:
        return "Character"
    
    for i in range(len(filtered) - 1):
        pair = f"{filtered[i]} {filtered[i+1]}"
        if pair in text:
            return pair

    return filtered[0]


async def generate_entity_bio(entity_name: str, context_text: str) -> str:
    """
    Synthesize a concise 2-sentence background character bio for the Gallery Wiki.
    """
    provider = get_provider()
    prompt = (
        f"You are a literary wiki editor. Based on the passage context below, write a concise 2-sentence character bio for \"{entity_name}\".\n"
        "Focus on identity, key traits, and role in the story. Do not spoil unread plot points.\n\n"
        f"Passage Context:\n\"{context_text[:1200]}\""
    )
    try:
        bio = await provider.generate_text(prompt=prompt)
        return bio.strip().strip('"')
    except Exception as e:
        log.warning("Failed to generate entity bio: %s", e)
        return context_text[:200]


async def visualize_passage(db: aiosqlite.Connection, book_id: int,
                            selected_text: str, para_hash: str,
                            mode: str = "scene") -> Dict[str, Any]:
    """
    Generate or retrieve a cached visual image for a passage.
    """
    cached = await database.get_image_by_hash_mode(db, book_id, para_hash, mode)
    if cached:
        return {
            "id": cached["id"],
            "book_id": cached["book_id"],
            "para_hash": cached["para_hash"],
            "mode": cached["mode"],
            "prompt": cached["prompt"],
            "image_url": cached["file_path"],
            "cached": True,
        }

    check_renderer()
    # Step 1: Synthesize prompt via LLM Art Director
    art_prompt = await create_scene_prompt(db, book_id, selected_text, para_hash, mode)

    # Step 2: Render image with concurrency lock
    async with _image_gen_lock:
        image_url = await generate_flux_image(art_prompt, filename_prefix=f"b{book_id}_{para_hash}", mode=mode)

    # Step 3: Cache in SQLite images table
    img_id = await database.insert_image(db, book_id, para_hash, mode, art_prompt, image_url)

    # Step 4: Upsert character portrait into Gallery Wiki if character mode
    if mode == "character":
        try:
            entity_name = _extract_character_entity_name(selected_text)
            bio = await generate_entity_bio(entity_name, selected_text)
            await database.upsert_gallery_entity(
                db, book_id, entity_name, "character", image_url, para_hash, bio=bio
            )
        except Exception as e:
            log.warning("Failed to auto-upsert gallery entity: %s", e)

    return {
        "id": img_id,
        "book_id": book_id,
        "para_hash": para_hash,
        "mode": mode,
        "prompt": art_prompt,
        "image_url": image_url,
        "cached": False,
    }


async def auto_visualize_chapter(db: aiosqlite.Connection, book_id: int,
                                 chapter_num: int) -> List[Dict[str, Any]]:
    """
    Scan a chapter upon entry, pick the 1-2 most descriptive scene paragraphs,
    generate visuals, and cache them for instant retrieval.
    """
    cached = await database.list_chapter_images(db, book_id, chapter_num)
    if cached and len(cached) > 0:
        return cached

    check_renderer()
    chapter_id = await database.resolve_chapter_id(db, book_id, chapter_num)
    if not chapter_id:
        return []

    paragraphs = await database.list_paragraphs(db, book_id, chapter_id)
    valid_paras = [p for p in paragraphs if len(p.get("text", "").strip()) > 80]
    if not valid_paras:
        return []

    # Format choices for LLM scene selector
    para_choices = [f"[{p['para_hash']}]: {p['text'][:120]}..." for p in valid_paras[:15]]
    
    prompt = (
        f"Analyze these paragraph snippets from chapter {chapter_num}:\n\n"
        + "\n".join(para_choices) +
        "\n\nPick the 1 or 2 paragraph hashes that contain the most visually evocative scenes, setting descriptions, or key moments. "
        "Return ONLY a JSON list of strings of the hashes, e.g. [\"a1b2c3d4\"]"
    )

    provider = get_provider()
    chosen_hashes = []
    try:
        res = await provider.generate_json(prompt=prompt, system="Select visual scene paragraph hashes.")
        if isinstance(res, list):
            chosen_hashes = res
        elif isinstance(res, dict) and "hashes" in res:
            chosen_hashes = res["hashes"]
    except Exception as e:
        log.warning("Auto scene detection fallback: %s", e)

    if not chosen_hashes:
        chosen_hashes = [valid_paras[0]["para_hash"]]
        if len(valid_paras) > 3:
            chosen_hashes.append(valid_paras[len(valid_paras) // 2]["para_hash"])

    visuals = []
    for p in valid_paras:
        if p["para_hash"] in chosen_hashes:
            try:
                vis = await visualize_passage(db, book_id, p["text"], p["para_hash"], mode="scene")
                vis["is_auto"] = True
                visuals.append(vis)
            except Exception as err:
                log.error("Failed auto visualization for para %s: %s", p["para_hash"], err)

    if visuals:
        await database.save_chapter_visuals(db, book_id, chapter_num, visuals)

    return visuals
