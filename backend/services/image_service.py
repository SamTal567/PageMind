"""
PageMind — AI Scene Visualizer Service.
Handles 3-tier context prompt directing (LLM Art Director via gpt-4o-mini),
image synthesis via Pollinations FLUX engine, local disk caching,
and auto-detection of key scene paragraphs in a chapter.
"""
import os
import json
import uuid
import urllib.parse
import logging
import httpx
import aiosqlite
from typing import Optional, List, Dict, Any

from ai_provider.registry import get_provider
import db as database
import rag

log = logging.getLogger(__name__)

# Disk storage for generated scene visualizer images
STORAGE_IMAGES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "storage", "images"))


import asyncio

_image_gen_lock = asyncio.Lock()


async def generate_flux_image(prompt: str, filename_prefix: str = "visual") -> str:
    """
    Generate an image using Pollinations FLUX/Turbo model with retry backoff & sequential queueing.
    Returns web path e.g. "/storage/images/visual_abc123.jpg".
    """
    os.makedirs(STORAGE_IMAGES_DIR, exist_ok=True)
    clean_prompt = prompt.strip()
    encoded_prompt = urllib.parse.quote(clean_prompt)
    
    filename = f"{filename_prefix}_{uuid.uuid4().hex[:10]}.jpg"
    filepath = os.path.join(STORAGE_IMAGES_DIR, filename)
    
    models = ["flux", "turbo", "flux-realism"]

    async with _image_gen_lock:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            for model_name in models:
                url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?model={model_name}&width=1024&height=1024&nologo=true"
                for attempt in range(3):
                    try:
                        resp = await client.get(url)
                        if resp.status_code == 200 and len(resp.content) > 1000:
                            with open(filepath, "wb") as f:
                                f.write(resp.content)
                            return f"/storage/images/{filename}"
                        elif resp.status_code == 429:
                            log.warning("Pollinations %s returned 429 (attempt %d/3). Retrying in 2s...", model_name, attempt + 1)
                            await asyncio.sleep(2.0 * (attempt + 1))
                        else:
                            log.warning("Pollinations %s returned %d: %s", model_name, resp.status_code, resp.text[:150])
                            break
                    except Exception as err:
                        log.warning("Image gen attempt failed (%s): %s", model_name, err)
                        await asyncio.sleep(1.5)

            raise RuntimeError("FLUX image generation queue is busy right now. Please wait a moment and try again.")



async def create_scene_prompt(db: aiosqlite.Connection, book_id: int,
                              selected_text: str, para_hash: str,
                              mode: str = "scene") -> str:
    """
    3-Tier Context Assembly Engine:
    1. Direct selected passage
    2. Surrounding chapter context window (para_index - 1, + 1)
    3. RAG vector search for book lore, characters, or environment traits
    """
    # Tier 2: Surrounding chapter context
    para_ctx = await database.get_paragraph_with_context(db, book_id, para_hash)
    surrounding_text = para_ctx["context_text"] if para_ctx else selected_text

    # Tier 3: RAG vector search for relevant context elsewhere in the book
    rag_chunks = await rag.search_vector_chunks(db, book_id, selected_text, limit=3)
    rag_context = "\n---\n".join([c["text"] for c in rag_chunks if c.get("para_hash") != para_hash])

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
        "abstract": "Focus on surreal, symbolic representation, geometric harmony, and artistic visual metaphor."
    }

    user_prompt = (
        f"Mode: {mode.upper()} ({mode_instructions.get(mode, 'scene')})\n\n"
        f"Selected Passage:\n\"{selected_text}\"\n\n"
        f"Surrounding Chapter Context:\n\"{surrounding_text[:600]}\"\n\n"
        f"Book Lore & Background Context:\n\"{rag_context[:400]}\"\n\n"
        "Generate ONLY the final image prompt text string for FLUX."
    )

    provider = get_provider()
    image_prompt = await provider.generate_text(prompt=user_prompt, system=system_prompt)
    return image_prompt.strip().strip('"')


async def visualize_passage(db: aiosqlite.Connection, book_id: int,
                            selected_text: str, para_hash: str,
                            mode: str = "scene") -> Dict[str, Any]:
    """
    Generate or fetch cached visualization for a paragraph passage.
    """
    # Check cache in images table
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

    # Step 1: Synthesize context-aware FLUX prompt
    art_prompt = await create_scene_prompt(db, book_id, selected_text, para_hash, mode)

    # Step 2: Render image using FLUX
    image_url = await generate_flux_image(art_prompt, filename_prefix=f"b{book_id}_{para_hash}")

    # Step 3: Store record in SQLite images table
    img_id = await database.insert_image(db, book_id, para_hash, mode, art_prompt, image_url)

    # Step 4: If character mode, upsert into Gallery for Character Wiki
    if mode == "character":
        try:
            words = selected_text.split()
            entity_name = words[0] if words else "Character"
            await database.upsert_gallery_entity(
                db, book_id, entity_name, "character", image_url, para_hash, bio=selected_text[:200]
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
    Automatically identify 1-2 top visual scene paragraphs in a chapter,
    generate FLUX artwork for them, and cache in chapter_visuals.
    """
    # Check cached chapter visuals
    cached = await database.list_chapter_images(db, book_id, chapter_num)
    if cached and len(cached) > 0:
        return cached

    # Resolve chapter_id
    chapter_id = await database.resolve_chapter_id(db, book_id, chapter_num)
    if not chapter_id:
        return []

    paragraphs = await database.list_paragraphs(db, book_id, chapter_id)
    # Filter non-empty paragraphs
    valid_paras = [p for p in paragraphs if len(p.get("text", "").strip()) > 80]
    if not valid_paras:
        return []

    # Pick top 1-2 paragraphs for auto-visualization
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

    # Fallback if LLM parsing failed or picked invalid hashes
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

    # Cache results in chapter_visuals table
    if visuals:
        await database.save_chapter_visuals(db, book_id, chapter_num, visuals)

    return visuals
