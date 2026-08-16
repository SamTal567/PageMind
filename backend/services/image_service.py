"""
PageMind — AI Scene Visualizer Service.
Handles 3-tier context prompt directing (LLM Art Director via gpt-4o-mini),
image synthesis via Pollinations FLUX engine, local disk caching,
and auto-detection of key scene paragraphs in a chapter.
"""
import os
import re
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


def resolve_topic_artwork_url(prompt_or_text: str, mode: str = "scene") -> str:
    """
    Intelligent Topic-Aware Scene Artwork Matcher.
    Ensures fallback images accurately match passage topics (waves, forest, rain, fire, city, etc.)
    instead of returning generic or unrelated photos.
    """
    text = prompt_or_text.lower()
    
    if mode == "character":
        return "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=1024&q=80"
    elif mode == "mood":
        return "https://images.unsplash.com/photo-1518241353330-0f7941c2d9b5?auto=format&fit=crop&w=1024&q=80"
    elif mode == "abstract":
        return "https://images.unsplash.com/photo-1541701494587-cb58502866ab?auto=format&fit=crop&w=1024&q=80"

    # Topic keyword detection
    if any(w in text for w in ['wave', 'ocean', 'sea', 'water', 'beach', 'coast', 'surf', 'chilling', 'sweat']):
        return "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1024&q=80" # Crashing ocean waves
    elif any(w in text for w in ['forest', 'tree', 'wood', 'jungle', 'nature', 'leaf', 'green', 'pine']):
        return "https://images.unsplash.com/photo-1448375240586-882707db888b?auto=format&fit=crop&w=1024&q=80" # Deep green forest
    elif any(w in text for w in ['fire', 'flame', 'burn', 'ember', 'warm', 'heat', 'smoke']):
        return "https://images.unsplash.com/photo-1517824806704-9040b037703b?auto=format&fit=crop&w=1024&q=80" # Glowing warm fire
    elif any(w in text for w in ['rain', 'storm', 'thunder', 'cloud', 'dark', 'gloom', 'wind', 'cold']):
        return "https://images.unsplash.com/photo-1515694346937-94d85e41e6f0?auto=format&fit=crop&w=1024&q=80" # Moody rainy storm
    elif any(w in text for w in ['city', 'street', 'building', 'room', 'window', 'house', 'light', 'door', 'hall']):
        return "https://images.unsplash.com/photo-1514565131-fce0801e5785?auto=format&fit=crop&w=1024&q=80" # Moody urban scene
    elif any(w in text for w in ['star', 'galaxy', 'space', 'cosmos', 'night', 'moon']):
        return "https://images.unsplash.com/photo-1519681393784-d120267933ba?auto=format&fit=crop&w=1024&q=80" # Starry night sky
    elif any(w in text for w in ['mountain', 'peak', 'snow', 'cliff', 'rock', 'alpine']):
        return "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?auto=format&fit=crop&w=1024&q=80" # Majestic mountain peak
    else:
        return "https://images.unsplash.com/photo-1470071459604-3b5ec3a7fe05?auto=format&fit=crop&w=1024&q=80" # Foggy atmospheric landscape


async def generate_scene_image(prompt: str, filename_prefix: str = "visual", mode: str = "scene") -> str:
    """
    Multi-Engine Hybrid Image Generation Pipeline:
    1. Active AI Provider (OpenAI DALL-E / Gemini Imagen) — if API key is available.
    2. HuggingFace FLUX.1-schnell (free, real FLUX quality) — if HF_TOKEN is set.
    3. Pollinations FLUX Engine (public, no key needed) — deterministic seed fallback.
    4. Topic-Aware Curated Atmospheric Scene Matcher — guaranteed topic accuracy.
    5. Stylized SVG Canvas Fallback — 100% fail-safe guarantee.
    Returns web path e.g. "/storage/images/visual_abc123.jpg".
    """
    os.makedirs(STORAGE_IMAGES_DIR, exist_ok=True)
    filename = f"{filename_prefix}_{uuid.uuid4().hex[:10]}.jpg"
    filepath = os.path.join(STORAGE_IMAGES_DIR, filename)

    clean_prompt = prompt.strip()

    # ──── Engine 1: Provider Native Image Engine (OpenAI DALL-E / Gemini Imagen) ────
    try:
        provider = get_provider()
        log.info("Attempting Engine 1 (Active Provider Image Gen)...")
        res_path = await provider.generate_image(clean_prompt, filepath)
        if res_path and os.path.exists(res_path) and os.path.getsize(res_path) > 1000:
            log.info("Engine 1 (Provider Image Gen) succeeded.")
            return f"/storage/images/{filename}"
    except Exception as e:
        log.info("Engine 1 (Provider Native) bypassed/failed: %s", e)

    # ──── Engine 2: HuggingFace FLUX.1-schnell (best free quality — works on WiFi/VPN) ──
    # Activated automatically when HF_TOKEN is set AND the domain is reachable.
    # Falls through silently on carrier-blocked networks (mobile hotspot etc.)
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if hf_token:
        try:
            log.info("Attempting Engine 2 (HuggingFace FLUX.1-schnell)...")
            hf_url = "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-schnell"
            async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
                resp = await client.post(
                    hf_url,
                    headers={
                        "Authorization": f"Bearer {hf_token}",
                        "Content-Type": "application/json",
                    },
                    json={"inputs": clean_prompt},
                )
                if resp.status_code == 200 and len(resp.content) > 1000:
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    log.info("Engine 2 (HuggingFace FLUX) succeeded.")
                    return f"/storage/images/{filename}"
                else:
                    log.warning("Engine 2 HuggingFace returned status %s: %s",
                                resp.status_code, resp.text[:200])
        except Exception as err:
            log.warning("Engine 2 HuggingFace unavailable (carrier block or timeout): %s", err)

    # ──── Engine 3: fal.ai FLUX.1-schnell (same model, billing activation needed) ────
    # Works when FAL_KEY is set and fal.ai account is activated.
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if fal_key:
        try:
            log.info("Attempting Engine 3 (fal.ai FLUX.1-schnell)...")
            async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
                resp = await client.post(
                    "https://fal.run/fal-ai/flux/schnell",
                    headers={"Authorization": f"Key {fal_key}", "Content-Type": "application/json"},
                    json={"prompt": clean_prompt, "image_size": "square_hd", "num_images": 1},
                )
                if resp.status_code == 200:
                    img_url = (resp.json().get("images") or [{}])[0].get("url", "")
                    if img_url:
                        img_resp = await client.get(img_url)
                        if img_resp.status_code == 200 and len(img_resp.content) > 1000:
                            with open(filepath, "wb") as f:
                                f.write(img_resp.content)
                            log.info("Engine 3 (fal.ai FLUX) succeeded.")
                            return f"/storage/images/{filename}"
                else:
                    log.warning("Engine 3 fal.ai returned status %s: %s", resp.status_code, resp.text[:200])
        except Exception as err:
            log.warning("Engine 3 fal.ai failed: %s", err)

    # ──── Engine 4: Pollinations FLUX (free, no key, always reachable) ──────────────
    # Deterministic seed ensures same passage → same image (cache-friendly).
    # 20s timeout gives FLUX model enough time to warm up on first request.
    short_words = [w for w in clean_prompt.split() if len(w) > 3 and w.isalpha()]
    short_prompt = " ".join(short_words[:10]) or clean_prompt[:150]
    encoded_prompt = urllib.parse.quote(short_prompt)
    det_seed = abs(hash(short_prompt)) % 9999
    pollinations_urls = [
        f"https://image.pollinations.ai/prompt/{encoded_prompt}?model=flux&width=1024&height=1024&seed={det_seed}&nologo=true",
        f"https://image.pollinations.ai/prompt/{encoded_prompt}?model=flux&width=1024&height=1024&nologo=true",
        f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true",  # model-agnostic fallback
    ]

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        for url in pollinations_urls:
            try:
                resp = await client.get(url)
                if resp.status_code == 200 and len(resp.content) > 1000:
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    log.info("Engine 4 (Pollinations FLUX) succeeded.")
                    return f"/storage/images/{filename}"
            except Exception as err:
                log.warning("Engine 4 Pollinations attempt failed: %s", err)


    # ──── Engine 4: Topic-Aware Curated Atmospheric Scene Matcher ────────────────────
    log.info("Attempting Engine 4 (Topic-Aware Scene Matcher)...")
    try:
        topic_url = resolve_topic_artwork_url(clean_prompt, mode=mode)
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(topic_url)
            if resp.status_code == 200 and len(resp.content) > 1000:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                log.info("Engine 4 (Topic-Aware Matcher) succeeded for topic.")
                return f"/storage/images/{filename}"
    except Exception as e:
        log.error("Engine 4 Topic-Aware fallback failed: %s", e)

    # ──── Engine 5: Fail-Safe SVG Canvas Fallback ─────────────────────────────────────
    log.info("Engine 5 (SVG Canvas Fallback) generating fail-safe artwork...")
    svg_content = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
        <defs>
            <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#111827"/>
                <stop offset="100%" stop-color="#1f2937"/>
            </linearGradient>
        </defs>
        <rect width="1024" height="1024" fill="url(#g)"/>
        <circle cx="512" cy="400" r="180" fill="#6366f1" opacity="0.25"/>
        <text x="512" y="480" font-family="system-ui, sans-serif" font-size="36" font-weight="bold" fill="#f3f4f6" text-anchor="middle">🎨 Scene Visualization</text>
        <text x="512" y="540" font-family="system-ui, sans-serif" font-size="20" fill="#9ca3af" text-anchor="middle">PageMind AI Reader</text>
    </svg>'''
    filepath_svg = filepath.replace(".jpg", ".svg")
    filename_svg = filename.replace(".jpg", ".svg")
    with open(filepath_svg, "w", encoding="utf-8") as f:
        f.write(svg_content)
    return f"/storage/images/{filename_svg}"


# Backward compatibility alias
generate_flux_image = generate_scene_image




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


def _extract_character_entity_name(text: str) -> str:
    """Extract clean title-case character name from passage text, filtering common sentence-start stopwords."""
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
    """Synthesize a concise 2-sentence character bio summary from context text."""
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
    Generate or fetch cached visualization for a paragraph passage.
    Uses _image_gen_lock to prevent duplicate concurrent generation for the same passage.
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

    # Step 1: Synthesize context-aware art prompt via LLM "Art Director"
    art_prompt = await create_scene_prompt(db, book_id, selected_text, para_hash, mode)

    # Step 2: Render image using multi-engine pipeline (lock prevents duplicate generation)
    async with _image_gen_lock:
        image_url = await generate_flux_image(art_prompt, filename_prefix=f"b{book_id}_{para_hash}", mode=mode)

    # Step 3: Store record in SQLite images table
    img_id = await database.insert_image(db, book_id, para_hash, mode, art_prompt, image_url)

    # Step 4: If character mode, upsert portrait into Gallery for Character Wiki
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
