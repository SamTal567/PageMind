"""
PageMind — FastAPI application.
All routes are defined here. Startup event initialises the SQLite database.
"""
from __future__ import annotations
import os
import json
import hashlib
from pathlib import Path
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
import logging

log = logging.getLogger(__name__)

dotenv_path = Path(__file__).resolve().parent.parent / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)
else:
    load_dotenv()

import db as database
import gemini
import rag
import parser as pdf_parser
from ai_provider.registry import get_provider, set_provider, get_config as get_ai_config

from models import (
    BookRecord, BookUploadResponse, BookUpdate,
    ChapterRecord, ChapterTextResponse,
    VisualizeRequest, VisualizeResponse,
    SuggestVisualsResponse,
    WordDefineRequest, WordCard, FsrsUpdateRequest,
    QuizGenerateRequest, QuizResponse,
    SlangScanRequest, SlangResponse,
    ChatRequest, ChatResponse,
    BookMetadataResponse,
    AnnotationCreate, AnnotationRecord,
    HighlightCreate, HighlightRecord,
    BookmarkCreate, BookmarkRecord,
)

STORAGE_PATH = os.getenv("STORAGE_PATH", "./storage")
BOOKS_DIR = f"{STORAGE_PATH}/books"
IMAGES_DIR = f"{STORAGE_PATH}/images"



@asynccontextmanager
async def lifespan(app: FastAPI):
    await database.init_db()
    Path(BOOKS_DIR).mkdir(parents=True, exist_ok=True)
    Path(IMAGES_DIR).mkdir(parents=True, exist_ok=True)

    yield


app = FastAPI(
    title="PageMind API",
    version="0.1.0",
    description="Backend for the PageMind AI reading companion",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated images as static files
app.mount("/images", StaticFiles(directory=IMAGES_DIR, check_dir=False), name="images")

# Serve PDF files for the native canvas reader
app.mount("/files", StaticFiles(directory=BOOKS_DIR, check_dir=False), name="files")
app.mount("/pdf", StaticFiles(directory=BOOKS_DIR, check_dir=False), name="books_pdf")


async def get_db():
    db = await database.get_db()
    try:
        yield db
    finally:
        await db.close()


# ─── Books ────────────────────────────────────────────────────────────────────

@app.post("/books/upload", response_model=BookUploadResponse, tags=["books"])
async def upload_book(file: UploadFile = File(...), db=Depends(get_db)):
    """
    Upload a PDF, extract text chapter-by-chapter with PyMuPDF,
    detect chapter structure, persist everything to SQLite.
    Returns the new book record with chapter count.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    content = await file.read()
    # Save PDF to disk
    safe_name = file.filename.replace(" ", "_")
    file_path = f"{BOOKS_DIR}/{safe_name}"
    with open(file_path, "wb") as f:
        f.write(content)

    # Extract metadata + chapters
    meta = pdf_parser.detect_title_author(file_path)
    chapters = pdf_parser.extract_chapters(file_path)

    if not chapters:
        import os
        os.remove(file_path)
        raise HTTPException(
            status_code=400,
            detail="Failed to parse text from the uploaded document. The file may be empty or encrypted."
        )

    book_id = await database.insert_book(
        db,
        title=meta["title"],
        author=meta["author"],
        file_path=file_path,
    )
    await database.insert_chapters(db, book_id, chapters)

    # Extract and store paragraph chunks with hashes for each chapter
    chapter_rows = await database.list_chapters(db, book_id)
    for ch_row, ch_data in zip(chapter_rows, chapters):
        paras = pdf_parser.extract_paragraphs(ch_data["text_content"])
        if paras:
            await database.insert_paragraphs(db, book_id, ch_row["id"], paras)

    return {
        "id": book_id,
        "title": meta["title"],
        "author": meta["author"],
        "cover_url": None,
        "chapters_count": len(chapters),
    }


@app.get("/books", response_model=List[BookRecord], tags=["books"])
async def list_books(db=Depends(get_db)):
    """Return all books in the library."""
    return await database.list_books(db)


@app.get("/books/{book_id}", response_model=BookRecord, tags=["books"])
async def get_book(book_id: int, db=Depends(get_db)):
    """Return a single book by ID."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.patch("/books/{book_id}", response_model=BookRecord, tags=["books"])
async def update_book(book_id: int, req: BookUpdate, db=Depends(get_db)):
    """Update book metadata (title, author)."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    await database.update_book(db, book_id, req.title, req.author)
    return await database.get_book(db, book_id)


@app.delete("/books/{book_id}", tags=["books"])
async def delete_book(book_id: int, db=Depends(get_db)):
    """Delete a book and all its related resources."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    await database.delete_book(db, book_id)
    return {"ok": True, "message": "Book deleted successfully"}


@app.get("/books/{book_id}/chapters", response_model=List[ChapterRecord], tags=["chapters"])
async def list_chapters(book_id: int, db=Depends(get_db)):
    """List all chapters for a book with titles and word counts."""
    return await database.list_chapters(db, book_id)


@app.get("/books/{book_id}/chapters/{chapter_num}/text",
         response_model=ChapterTextResponse, tags=["chapters"])
async def get_chapter_text(book_id: int, chapter_num: int, db=Depends(get_db)):
    """Get full chapter text for AI processing."""
    chapter = await database.get_chapter_text(db, book_id, chapter_num)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
        
    paragraphs = await database.list_paragraphs(db, book_id, chapter["id"])
    
    return {
        "chapter_id": chapter["id"],
        "number": chapter["number"],
        "title": chapter.get("title"),
        "text_content": chapter["text_content"],
        "paragraphs": [
            {
                "index": p["para_index"],
                "para_hash": p["para_hash"],
                "text": p["text"]
            }
            for p in paragraphs
        ],
        "word_count": chapter["word_count"],
    }




@app.get("/books/{book_id}/metadata", response_model=BookMetadataResponse, tags=["books"])
async def get_book_metadata(book_id: int, db=Depends(get_db)):
    """Fetch cover image and description from Google Books API."""
    import httpx
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    query = f"{book['title']} {book['author'] or ''}".strip()
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://www.googleapis.com/books/v1/volumes",
            params={"q": query, "maxResults": 1},
            timeout=10,
        )
    if resp.status_code != 200:
        return {}
    data = resp.json()
    items = data.get("volumeInfo", {}) if "items" not in data else data["items"][0].get("volumeInfo", {})
    return {
        "cover_url": items.get("imageLinks", {}).get("thumbnail"),
        "description": items.get("description"),
        "published_date": items.get("publishedDate"),
        "categories": items.get("categories", []),
    }


# ─── Admin ───────────────────────────────────────────────────────────────────

@app.post("/admin/reparse/{book_id}", tags=["admin"])
async def reparse_book(book_id: int, db=Depends(get_db)):
    """Re-run chapter extraction on an existing book's PDF."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    chapters = pdf_parser.extract_chapters(book["file_path"])
    await database.delete_chapters(db, book_id)
    await database.insert_chapters(db, book_id, chapters)

    # Rebuild paragraph chunks
    chapter_rows = await database.list_chapters(db, book_id)
    for ch_row, ch_data in zip(chapter_rows, chapters):
        paras = pdf_parser.extract_paragraphs(ch_data["text_content"])
        if paras:
            await database.insert_paragraphs(db, book_id, ch_row["id"], paras)

    return {"chapters_found": len(chapters)}


# ─── AI Settings ─────────────────────────────────────────────────────────────

@app.get("/settings/ai", tags=["settings"])
async def get_ai_settings():
    """Return current AI provider configuration."""
    cfg = get_ai_config()
    # Mask API key for security
    safe = cfg.copy()
    if safe.get("api_key"):
        safe["api_key"] = safe["api_key"][:4] + "..." + safe["api_key"][-4:] if len(safe.get("api_key", "")) > 8 else "***"
    return safe


@app.post("/settings/ai", tags=["settings"])
async def update_ai_settings(config: dict):
    """
    Switch AI provider at runtime.
    Body: {"provider": "gemini|openai|openrouter|ollama|custom",
           "api_key": "...", "text_model": "...", "base_url": "...",
           "image_model": "...", "embedding_model": "..."}
    """
    set_provider(config)
    return {"ok": True, "provider": config.get("provider")}


# ─── Highlights ──────────────────────────────────────────────────────────────

@app.post("/books/{book_id}/highlights", tags=["highlights"])
async def save_highlight(book_id: int, req: HighlightCreate, db=Depends(get_db)):
    """Save a text highlight (yellow=quote, green=word, pink=visualize)."""
    chapter_row_id = await database.resolve_chapter_id(db, book_id, req.chapter_id)
    highlight_id = await database.insert_highlight(
        db, book_id, chapter_row_id, req.para_hash, req.color, req.selected_text, req.note
    )
    return {"id": highlight_id}


@app.get("/books/{book_id}/highlights", tags=["highlights"])
async def list_highlights(book_id: int, chapter: int | None = None, db=Depends(get_db)):
    """Return all highlights for a book, optionally filtered by chapter number."""
    return await database.list_highlights(db, book_id, chapter)


# ─── Bookmarks ──────────────────────────────────────────────────────────────

@app.post("/books/{book_id}/bookmarks", tags=["bookmarks"])
async def create_bookmark(book_id: int, req: BookmarkCreate, db=Depends(get_db)):
    """Add a bookmark at a chapter + page."""
    bm_id = await database.insert_bookmark(
        db, book_id, req.chapter_num, req.page_number, req.label
    )
    return {"id": bm_id}


@app.get("/books/{book_id}/bookmarks", response_model=List[BookmarkRecord], tags=["bookmarks"])
async def list_bookmarks(book_id: int, db=Depends(get_db)):
    """Return all bookmarks for a book."""
    return await database.list_bookmarks(db, book_id)


@app.delete("/books/{book_id}/bookmarks/{bookmark_id}", tags=["bookmarks"])
async def delete_bookmark(book_id: int, bookmark_id: int, db=Depends(get_db)):
    """Remove a bookmark."""
    await database.delete_bookmark(db, bookmark_id)
    return {"ok": True}


@app.get("/books/{book_id}/bookmarks/check", tags=["bookmarks"])
async def check_bookmark(book_id: int, chapter: int, page: int = 0, db=Depends(get_db)):
    """Check if a bookmark exists for a chapter + page."""
    bm = await database.get_bookmark(db, book_id, chapter, page)
    return {"bookmarked": bm is not None, "bookmark": bm}


# ─── Annotations ─────────────────────────────────────────────────────────────

@app.post("/books/{book_id}/annotations", tags=["annotations"])
async def create_annotation(book_id: int, req: AnnotationCreate, db=Depends(get_db)):
    """Save a note and/or emoji reactions on a paragraph."""
    chapter_row_id = await database.resolve_chapter_id(db, book_id, req.chapter_id)
    ann_id = await database.insert_annotation(
        db, book_id, req.para_hash, chapter_row_id or req.chapter_id,
        req.note_text, req.emojis
    )
    return {"id": ann_id}


@app.get("/books/{book_id}/annotations", tags=["annotations"])
async def list_annotations(book_id: int, db=Depends(get_db)):
    """Return all annotations for a book."""
    return await database.list_annotations(db, book_id)


# ─── Visualizer ───────────────────────────────────────────────────────────────

@app.post("/visualize", response_model=VisualizeResponse, tags=["ai"])
async def visualize(req: VisualizeRequest, db=Depends(get_db)):
    """
    Generate an image for the selected passage.
    1. Gemini Flash turns the passage into a cinematic image prompt.
    2. Gemini image generation renders the image.
    3. Image saved to disk; URL returned.
    """
    try:
        image_prompt = await gemini.build_image_prompt(req.selected_text, req.mode)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Prompt generation failed: {e}")

    output_path = f"{IMAGES_DIR}/{req.book_id}/{req.para_hash}.jpg"
    try:
        await gemini.generate_image(image_prompt, output_path)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Image generation failed: {e}")

    await database.insert_image(db, req.book_id, req.para_hash, req.mode, image_prompt, output_path)

    image_url = f"/images/{req.book_id}/{req.para_hash}.jpg"
    return {
        "image_url": image_url,
        "prompt": image_prompt,
        "mode": req.mode,
        "para_hash": req.para_hash,
    }


# ─── Auto-Suggest Visuals ────────────────────────────────────────────────────

@app.post("/books/{book_id}/chapters/{chapter_num}/suggest-visuals", tags=["ai"])
async def suggest_visuals(book_id: int, chapter_num: int, db=Depends(get_db)):
    """
    Use Gemini to pick the 2-3 most vivid paragraphs, generate images for them,
    and return the results with para_index so the frontend can place them inline.
    """
    chapter = await database.get_chapter_text(db, book_id, chapter_num)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    text = chapter["text_content"]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    # Check if images already exist for this chapter
    existing = await database.list_chapter_images(db, book_id, chapter_num)
    if existing:
        return {"images": existing}

    try:
        # Ask Gemini to pick visually vivid paragraphs
        prompt = "Here is a chapter of a book. Pick the 3 most visually vivid paragraphs (e.g. scenery, action, striking character descriptions) to generate illustrations for.\n\n"
        for i, p in enumerate(paragraphs):
            prompt += f"[{i}] {p[:200]}...\n" # Truncate to save tokens
            
        system_instruction = "You are an art director. Return strictly a JSON array of objects like this: [{'index': int, 'reason': str}]."
        picks = await gemini.generate_json(prompt, system=system_instruction)
        
        # Ensure it's a list
        if not isinstance(picks, list):
            if isinstance(picks, dict) and "picks" in picks:
                picks = picks["picks"]
            else:
                picks = []
                
    except Exception as e:
        import logging
        error_msg = str(e)
        logging.getLogger(__name__).warning("suggest-visuals failed: %s", error_msg)
        if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
            raise HTTPException(status_code=429, detail="Gemini rate limit exceeded. Please wait a minute and try again.")
        # Instead of 502, return empty images so the UI doesn't break
        return {"images": []}

    results = []
    for pick in picks[:3]:
        idx = pick.get("index", 0)
        if idx < 0 or idx >= len(paragraphs):
            continue
        para_text = paragraphs[idx]
        para_hash = f"ch{chapter_num}_p{idx}"

        try:
            image_prompt = await gemini.build_image_prompt(para_text, "scene")
            output_path = f"{IMAGES_DIR}/{book_id}/{para_hash}.jpg"
            await gemini.generate_image(image_prompt, output_path)
            await database.insert_image(db, book_id, para_hash, "auto", image_prompt, output_path)

            results.append({
                "para_index": idx,
                "image_url": f"/images/{book_id}/{para_hash}.jpg",
                "prompt": image_prompt,
            })
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Image gen failed for para %d: %s", idx, e)
            continue

    # Cache the results
    await database.save_chapter_visuals(db, book_id, chapter_num, results)

    return {"images": results}


@app.get("/books/{book_id}/chapters/{chapter_num}/visuals", tags=["ai"])
async def get_chapter_visuals(book_id: int, chapter_num: int, db=Depends(get_db)):
    """Return cached auto-generated visuals for a chapter."""
    images = await database.list_chapter_images(db, book_id, chapter_num)
    return {"images": images}


# ─── Word Deck ────────────────────────────────────────────────────────────────

@app.post("/word/define", response_model=WordCard, tags=["vocabulary"])
async def define_word(req: WordDefineRequest, db=Depends(get_db)):
    """Add a word to the deck with AI-generated definition, examples, and POS. Uses ai_cache."""
    clean_word = req.word.strip()
    clean_sentence = (req.sentence or "").strip()
    if len(clean_sentence) > 300:
        clean_sentence = clean_sentence[:300] + "..."

    cache_key = f"word_def_{clean_word.lower()}"
    cached_data = await database.get_ai_cache(db, cache_key)
    
    data = None
    if isinstance(cached_data, dict):
        def_text = cached_data.get("definition", "")
        if def_text and not def_text.startswith("Definition for "):
            data = cached_data

    if not data:
        provider = get_provider()
        prompt = (
            f"Provide a clear, concise dictionary definition and context breakdown for the word '{clean_word}' "
            f"as used in this context: \"{clean_sentence}\".\n"
            "Return strictly a JSON object with this exact structure:\n"
            "{\n"
            "  \"definition\": \"clear, accurate definition\",\n"
            "  \"part_of_speech\": \"noun/verb/adjective/adverb\",\n"
            "  \"examples\": [\"example sentence 1\", \"example sentence 2\"]\n"
            "}"
        )
        try:
            data = await provider.generate_json(prompt)
            if isinstance(data, dict) and data.get("definition") and not data.get("definition").startswith("Definition for "):
                await database.set_ai_cache(db, cache_key, "vocabulary", data)
            else:
                data = {
                    "definition": f"Definition for {clean_word}",
                    "part_of_speech": "noun",
                    "examples": [clean_sentence]
                }
        except Exception as e:
            # Fallback if AI provider fails
            data = {
                "definition": f"Definition for {clean_word}",
                "part_of_speech": "noun",
                "examples": [clean_sentence]
            }

    chapter_row_id = await database.resolve_chapter_id(db, req.book_id, req.chapter_id)

    card_id = await database.insert_word_card(
        db,
        book_id=req.book_id,
        chapter_id=chapter_row_id,
        word=clean_word,
        definition=data.get("definition", f"Definition for {clean_word}"),
        part_of_speech=data.get("part_of_speech", "noun"),
        book_sentence=clean_sentence,
        examples=data.get("examples", [clean_sentence]),
    )
    return {
        "id": card_id,
        "book_id": req.book_id,
        "chapter_id": chapter_row_id,
        "word": clean_word,
        "definition": data.get("definition", f"Definition for {clean_word}"),
        "part_of_speech": data.get("part_of_speech", "noun"),
        "book_sentence": clean_sentence,
        "examples": data.get("examples", [clean_sentence]),
        "correct_count": 0,
        "wrong_count": 0,
        "due": None,
        "stability": 0.0,
        "difficulty": 0.0,
        "elapsed_days": 0,
        "scheduled_days": 0,
        "reps": 0,
        "lapses": 0,
        "state": 0,
    }


@app.patch("/words/{word_id}/fsrs", tags=["vocabulary"])
async def update_word_fsrs(word_id: int, req: FsrsUpdateRequest, db=Depends(get_db)):
    """Update FSRS scheduling state for a flashcard after review."""
    await database.update_word_fsrs(db, word_id, req.dict())
    return {"ok": True, "id": word_id}


@app.get("/books/{book_id}/words", response_model=List[WordCard], tags=["vocabulary"])
async def list_word_cards(book_id: int, db=Depends(get_db)):
    """Return all word deck cards for a book."""
    return await database.list_word_cards(db, book_id)


# ─── Quiz ─────────────────────────────────────────────────────────────────────

@app.post("/quiz/generate", response_model=QuizResponse, tags=["ai"])
async def generate_quiz(req: QuizGenerateRequest, db=Depends(get_db)):
    """Generate chapter quiz questions using active AI provider."""
    chapter = await database.get_chapter_text(db, req.book_id, req.chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    words_raw = await database.list_word_cards(db, req.book_id)
    vocab = [w["word"] for w in words_raw if w["chapter_id"] == req.chapter_id]

    provider = get_provider()
    words_str = ", ".join(vocab) if vocab else "none"
    prompt = (
        "You are an educational quiz generator for a literary reading app. "
        "Given a chapter text and vocabulary words, generate 5 quiz questions as JSON.\n"
        f"Vocabulary words: {words_str}\n\n"
        f"Chapter text (excerpt):\n{chapter['text_content'][:4000]}\n\n"
        'Format strictly as JSON: {"questions": [{"question": "...", "options": ["A","B","C","D"], "answer": "correct option"}]}'
    )
    try:
        result = await provider.generate_json(prompt)
        if isinstance(result, dict) and "questions" in result:
            return result
        return {"questions": []}
    except Exception as e:
        log.error("Quiz generation error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")


# ─── Slang Scanner ────────────────────────────────────────────────────────────

@app.post("/slang/scan", response_model=SlangResponse, tags=["ai"])
async def scan_slang(req: SlangScanRequest, db=Depends(get_db)):
    """Scan a chapter for slang, idioms, and culturally-loaded phrases."""
    chapter = await database.get_chapter_text(db, req.book_id, req.chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    provider = get_provider()
    prompt = (
        "You are a cultural language expert. Scan this chapter excerpt for slang, idioms, and colloquialisms.\n"
        f"Chapter text:\n{chapter['text_content'][:4000]}\n\n"
        'Return strictly JSON: {"phrases": [{"phrase": "...", "literal_meaning": "...", "actual_meaning": "...", "examples": ["ex 1", "ex 2"]}]}'
    )
    try:
        result = await provider.generate_json(prompt)
        if isinstance(result, dict) and "phrases" in result:
            return result
        return {"phrases": []}
    except Exception as e:
        log.error("Slang scan error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")


# ─── Chatbot ──────────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse, tags=["ai"])
async def chat(req: ChatRequest, db=Depends(get_db)):
    """
    RAG-powered Reading Companion Chatbot.
    Retrieves top semantically matching paragraph chunks via sqlite-vec,
    packages full book context, and queries active AI provider (gpt-4o-mini).
    """
    book = await database.get_book(db, req.book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    history = await database.get_chat_history(db, req.book_id, req.session_id)
    chapter_num = book.get("progress_chapter", 1) or 1
    chapter = await database.get_chapter_text(db, req.book_id, chapter_num)
    chapter_title = chapter.get("title", f"Chapter {chapter_num}") if chapter else f"Chapter {chapter_num}"

    # Perform lightweight RAG vector search
    retrieved_chunks = await rag.search_vector_chunks(db, req.book_id, req.message, limit=4)
    context_str = ""
    if retrieved_chunks:
        context_blocks = [f"[{i+1}] {c['text']}" for i, c in enumerate(retrieved_chunks)]
        context_str = "\n\nRELEVANT BOOK PASSAGES (RAG RETRIEVED):\n" + "\n\n".join(context_blocks)

    system_prompt = (
        f'You are PageMind, a warm, intelligent reading companion for the book "{book["title"]}" by {book.get("author", "Unknown")}.\n'
        f'The user is currently reading Chapter {chapter_num}: "{chapter_title}".\n'
        f'{context_str}\n\n'
        "Instructions:\n"
        "- Answer the user's question accurately using the relevant book passages and your literary knowledge.\n"
        "- Be warm, engaging, and concise (2-4 paragraphs maximum).\n"
        "- If referencing book details, explain them naturally.\n"
        "- Do not spoil major unread plot points unless explicitly asked."
    )

    # Format conversation history for provider
    messages = [
        {"role": "user" if m["role"] == "user" else "assistant", "content": m["content"]}
        for m in history
    ]
    messages.append({"role": "user", "content": req.message})

    # Save user message to database
    await database.insert_chat_message(db, req.book_id, req.session_id, "user", req.message)

    provider = get_provider()
    try:
        reply = await provider.chat(messages, system=system_prompt)
    except Exception as e:
        log.error("Chatbot provider error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")

    # Save assistant response to database
    await database.insert_chat_message(db, req.book_id, req.session_id, "assistant", reply)
    return {"role": "assistant", "content": reply}


@app.get("/books/{book_id}/chat/{session_id}", tags=["ai"])
async def get_chat_history(book_id: int, session_id: str, db=Depends(get_db)):
    """Retrieve chat history for a session."""
    return await database.get_chat_history(db, book_id, session_id)


# ─── Health ───────────────────────────────────────────────────────────────────

@app.get("/health", tags=["system"])
async def health():
    """Quick health check."""
    return {"status": "ok", "service": "pagemind-api"}
