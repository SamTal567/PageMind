"""
PageMind — FastAPI Application Core & REST API Routes.

This module serves as the primary entry point for the backend server:
  1. **Lifecycle & Setup**: Initializes async SQLite (`aiosqlite`) and creates storage directories.
  2. **Static Asset Mounting**: Serves generated FLUX images (`/storage/images`) and uploaded PDFs (`/pdf`, `/files`).
  3. **Dependency Injection**: `get_db()` yields thread-safe async SQLite connections.
  4. **Domain Route Handlers**:
     - **Books & Library**: PDF upload, cascade parsing, metadata retrieval, background RAG indexing.
     - **Chapters**: Formatted text extraction and paragraph retrieval.
     - **AI Scene Visualizer**: On-demand and chapter auto-visualization using multi-engine fallback.
     - **Word Deck & FSRS**: AI vocabulary context extraction & Free Spaced Repetition Scheduler.
     - **Linguistic Quiz & Slang Scanner**: 5-archetype quiz generation and cultural idiom discovery.
     - **RAG Chatbot**: Multi-turn reading assistant grounded with vector similarity book excerpts.
     - **Reader Annotations & Gallery Wiki**: Highlights, margin notes, bookmarks, character wiki cards.
     - **AI Configuration**: Runtime model switching and provider status queries.
"""
from __future__ import annotations
import os
import json
import hashlib
import tempfile
import shutil
from pathlib import Path
from contextlib import asynccontextmanager
from collections import defaultdict
from typing import List
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
import logging

log = logging.getLogger(__name__)

# Load environment configuration (.env in project root)
dotenv_path = Path(__file__).resolve().parent.parent / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)
else:
    load_dotenv()

import db as database
import gemini
import rag
import parser as pdf_parser
import services.image_service as image_service
from services.pdf_media_service import book_media_dir, finalize_book_media, remove_book_media
from ai_provider.registry import get_provider, set_provider, get_config as get_ai_config, get_provider_info

from models import (
    BookRecord, BookUploadResponse, BookUpdate,
    ChapterRecord, ChapterTextResponse,
    VisualizeRequest, VisualizeResponse,
    SuggestVisualsResponse,
    WordDefineRequest, WordCard, FsrsUpdateRequest,
    QuizGenerateRequest, QuizResponse, QuizSubmitRequest,
    SlangScanRequest, SlangResponse,
    ChatRequest, ChatResponse,
    BookMetadataResponse,
    AnnotationCreate, AnnotationRecord,
    HighlightCreate, HighlightRecord,
    BookmarkCreate, BookmarkRecord,
    GalleryAddRequest, GalleryBioRequest, GalleryEntityRecord,
    AISettingsRequest, AISettingsResponse,
)

STORAGE_PATH = os.getenv("STORAGE_PATH", "./storage")
BOOKS_DIR = f"{STORAGE_PATH}/books"
IMAGES_DIR = f"{STORAGE_PATH}/images"
PDF_MEDIA_DIR = f"{STORAGE_PATH}/pdf-media"


# ─────────────────────────────────────────────────────────────────────────────
# 1. Application Lifespan & Initialization
# ─────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Lifespan Manager:
      - Runs database schema creation & `sqlite-vec` initialization on startup.
      - Ensures storage directories for books and images exist on disk.
    """
    await database.init_db()
    Path(BOOKS_DIR).mkdir(parents=True, exist_ok=True)
    Path(IMAGES_DIR).mkdir(parents=True, exist_ok=True)
    Path(PDF_MEDIA_DIR).mkdir(parents=True, exist_ok=True)

    yield


app = FastAPI(
    title="PageMind API",
    version="0.1.0",
    description="Backend API for the PageMind AI reading companion",
    lifespan=lifespan,
)

# Enable CORS for frontend development servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount local filesystem static directories
app.mount("/images", StaticFiles(directory=IMAGES_DIR, check_dir=False), name="images")
app.mount("/storage/images", StaticFiles(directory=IMAGES_DIR, check_dir=False), name="storage_images")
app.mount("/pdf-media", StaticFiles(directory=PDF_MEDIA_DIR, check_dir=False), name="pdf_media")


# Serve PDF files for the native canvas reader
app.mount("/files", StaticFiles(directory=BOOKS_DIR, check_dir=False), name="files")
app.mount("/pdf", StaticFiles(directory=BOOKS_DIR, check_dir=False), name="books_pdf")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Database Dependency
# ─────────────────────────────────────────────────────────────────────────────

async def get_db():
    """
    FastAPI async dependency yielding a configured SQLite connection with WAL & vector extensions.
    Ensures connection is cleanly closed upon request completion.
    """
    db = await database.get_db()
    try:
        yield db
    finally:
        await db.close()


def to_media_block(item: dict, request: Request) -> dict:
    return {
        "type": item["media_type"],
        "id": item["id"],
        "source_page": item["source_page"],
        "url": str(request.url_for("pdf_media", path=f"{item['book_id']}/{Path(item['file_path']).name}")),
        "width": item["width"],
        "height": item["height"],
        "caption": item.get("caption"),
    }


def to_paragraph_record(row: dict) -> dict:
    return {
        "index": row["para_index"],
        "para_hash": row["para_hash"],
        "text": row["text"],
        "type": row.get("block_type") or "paragraph",
        "level": row.get("block_level"),
        "kind": row.get("list_kind"),
        "marker": row.get("list_marker"),
        "label": row.get("label"),
        "source_page": row.get("source_page"),
    }


def to_text_block(row: dict) -> dict:
    block_type = row.get("block_type") or "paragraph"
    block = {
        "type": block_type,
        "index": row["para_index"],
        "para_hash": row["para_hash"],
        "text": row["text"],
        "source_page": row.get("source_page"),
    }
    if block_type == "heading":
        block["level"] = row.get("block_level")
    elif block_type == "list_item":
        block.update(
            kind=row.get("list_kind"),
            marker=row.get("list_marker"),
            level=row.get("block_level"),
        )
    elif block_type == "definition":
        block["label"] = row.get("label")
    return block


def group_list_blocks(blocks: list[dict]) -> list[dict]:
    grouped = []
    for block in blocks:
        if block["type"] == "list_item":
            if not grouped or grouped[-1]["type"] != "list":
                grouped.append({"type": "list", "items": []})
            grouped[-1]["items"].append(
                {key: value for key, value in block.items() if key != "type"}
            )
        else:
            grouped.append(block)
    return grouped


def build_content_blocks(text_blocks: list[dict], media: list[dict], request: Request) -> list[dict]:
    by_anchor: dict[int, list[dict]] = defaultdict(list)
    for item in media:
        by_anchor[item["after_para_index"]].append(item)
    blocks = [to_media_block(item, request) for item in by_anchor.pop(-1, [])]
    for block in text_blocks:
        blocks.append(block)
        blocks.extend(to_media_block(item, request) for item in by_anchor.pop(block["index"], []))
    return group_list_blocks(blocks)


def restore_book_media_from_backup(book_id: int, temp_root: Path) -> None:
    """Restore the pre-reparse media directory after a failed replacement."""
    media_root = Path(PDF_MEDIA_DIR)
    current_dir = book_media_dir(media_root, book_id)
    backup_dir = temp_root / "previous-media"
    remove_book_media(media_root, book_id)
    if backup_dir.exists():
        shutil.move(str(backup_dir), str(current_dir))


def replace_book_media_from_staging(staging_root: Path, book_id: int, temp_root: Path) -> None:
    """Replace one validated media directory after its staged files are ready."""
    media_root = Path(PDF_MEDIA_DIR)
    current_dir = book_media_dir(media_root, book_id)
    staged_dir = book_media_dir(staging_root, book_id)
    backup_dir = temp_root / "previous-media"
    try:
        if current_dir.exists():
            shutil.move(str(current_dir), str(backup_dir))
        if staged_dir.exists():
            shutil.move(str(staged_dir), str(current_dir))
    except OSError:
        restore_book_media_from_backup(book_id, temp_root)
        raise


def build_upload_book_path(filename: str) -> Path:
    """
    Generate a secure, randomized server-controlled path for uploaded PDFs
    to prevent path traversal vulnerabilities.
    """
    return Path(BOOKS_DIR).resolve() / f"{uuid4().hex}.pdf"


# ─────────────────────────────────────────────────────────────────────────────
# 3. Books & Library Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/books/upload", response_model=BookUploadResponse, tags=["books"])
async def upload_book(background_tasks: BackgroundTasks, file: UploadFile = File(...), db=Depends(get_db)):
    """
    Upload a book PDF:
      1. Validates and writes file safely to disk.
      2. Executes 3-Tier PDF cascade parsing to detect title, author, and chapters.
      3. Chunks chapters into paragraphs with deterministic SHA-256 hashes.
      4. Dispatches background task to compute vector embeddings in SQLite (`docs_vec`).
    """
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    content = await file.read()
    # Save PDF to disk
    file_path = build_upload_book_path(filename)
    try:
        with open(file_path, "wb") as f:
            f.write(content)

        with tempfile.TemporaryDirectory(dir=STORAGE_PATH) as temp_dir:
            meta = pdf_parser.detect_title_author(str(file_path))
            chapters = pdf_parser.extract_chapters(
                str(file_path),
                media_output_dir=temp_dir,
                structured_text=True,
            )

            if not chapters:
                raise HTTPException(
                    status_code=400,
                    detail="Failed to parse text from the uploaded document. The file may be empty or encrypted."
                )

            try:
                await db.execute("BEGIN")
                book_id = await database.insert_book(
                    db,
                    title=meta["title"],
                    author=meta["author"],
                    file_path=str(file_path),
                    commit=False,
                )
                await database.insert_chapters(db, book_id, chapters, commit=False)

                chapter_rows = await database.list_chapters(db, book_id)
                for ch_row, ch_data in zip(chapter_rows, chapters):
                    paragraphs = ch_data.get("blocks") or pdf_parser.extract_paragraphs(
                        ch_data["text_content"]
                    )
                    if paragraphs:
                        await database.insert_paragraphs(
                            db, book_id, ch_row["id"], paragraphs, commit=False
                        )
                await db.commit()
            except Exception:
                await db.rollback()
                raise

            try:
                for chapter_id, media in finalize_book_media(
                    Path(PDF_MEDIA_DIR), book_id, chapter_rows, chapters, Path(temp_dir)
                ):
                    if media:
                        await database.insert_chapter_media(db, book_id, chapter_id, media)
            except Exception:
                log.exception("PDF media finalization failed for uploaded book %s", book_id)
                await database.delete_chapter_media(db, book_id)
                remove_book_media(Path(PDF_MEDIA_DIR), book_id)
    except Exception:
        file_path.unlink(missing_ok=True)
        raise

    # Trigger async background RAG vector embedding indexing
    background_tasks.add_task(rag.auto_index_book_background, book_id)

    return {
        "id": book_id,
        "title": meta["title"],
        "author": meta["author"],
        "cover_url": None,
        "chapters_count": len(chapters),
    }


@app.get("/books", response_model=List[BookRecord], tags=["books"])
async def list_books(db=Depends(get_db)):
    """Return all books in the user library ordered newest first."""
    return await database.list_books(db)


@app.get("/books/{book_id}", response_model=BookRecord, tags=["books"])
async def get_book(book_id: int, db=Depends(get_db)):
    """Return metadata for a single book by ID."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.patch("/books/{book_id}", response_model=BookRecord, tags=["books"])
async def update_book(book_id: int, req: BookUpdate, db=Depends(get_db)):
    """Update editable book metadata (title, author)."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    await database.update_book(db, book_id, req.title, req.author)
    return await database.get_book(db, book_id)


@app.delete("/books/{book_id}", tags=["books"])
async def delete_book(book_id: int, db=Depends(get_db)):
    """Delete a book, its files on disk, vector embeddings, and all child data."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    await database.delete_book(db, book_id)
    remove_book_media(Path(PDF_MEDIA_DIR), book_id)
    return {"ok": True, "message": "Book deleted successfully"}


# ─────────────────────────────────────────────────────────────────────────────
# 4. Chapters & Reading Content
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/books/{book_id}/chapters", response_model=List[ChapterRecord], tags=["chapters"])
async def list_chapters(book_id: int, db=Depends(get_db)):
    """List all chapter summaries for a book with titles and word counts."""
    return await database.list_chapters(db, book_id)


@app.get("/books/{book_id}/chapters/{chapter_num}/text",
         response_model=ChapterTextResponse, tags=["chapters"])
async def get_chapter_text(book_id: int, chapter_num: int, request: Request, db=Depends(get_db)):
    """
    Return full text content and paragraph-level hash records for a chapter.
    Used by the frontend reading canvas to render interactive paragraphs.
    """
    chapter = await database.get_chapter_text(db, book_id, chapter_num)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
        
    paragraphs = await database.list_paragraphs(db, book_id, chapter["id"])
    
    paragraph_records = [to_paragraph_record(paragraph) for paragraph in paragraphs]
    text_blocks = [to_text_block(paragraph) for paragraph in paragraphs]
    media = await database.list_chapter_media(db, book_id, chapter["id"])

    return {
        "chapter_id": chapter["id"],
        "number": chapter["number"],
        "title": chapter.get("title"),
        "text_content": chapter["text_content"],
        "paragraphs": paragraph_records,
        "word_count": chapter["word_count"],
        "content_blocks": build_content_blocks(text_blocks, media, request),
    }


@app.get("/books/{book_id}/metadata", response_model=BookMetadataResponse, tags=["books"])
async def get_book_metadata(book_id: int, db=Depends(get_db)):
    """Fetch external cover image and synopsis from the public Google Books API."""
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


@app.post("/admin/reparse/{book_id}", tags=["admin"])
async def reparse_book(book_id: int, db=Depends(get_db)):
    """Re-run the PDF parsing engine on an existing book to refresh chapter boundaries."""
    book = await database.get_book(db, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    with tempfile.TemporaryDirectory(dir=STORAGE_PATH) as temp_dir:
        chapters = pdf_parser.extract_chapters(book["file_path"], media_output_dir=temp_dir)
        if not chapters:
            raise HTTPException(status_code=400, detail="Failed to parse text from the book document")

        parsed_paragraphs = [pdf_parser.extract_paragraphs(chapter["text_content"]) for chapter in chapters]
        staging_root = Path(temp_dir) / "finalized-media"
        try:
            staged_media = finalize_book_media(
                staging_root,
                book_id,
                [{"id": index} for index in range(len(chapters))],
                chapters,
                Path(temp_dir),
            )
            replace_book_media_from_staging(staging_root, book_id, Path(temp_dir))
        except Exception as exc:
            log.exception("PDF media finalization failed while reparsing book %s", book_id)
            raise HTTPException(status_code=500, detail="Failed to finalize extracted media") from exc

        try:
            await db.execute("BEGIN")
            paragraph_links = await database.capture_paragraph_links(db, book_id)
            await database.delete_chapters(db, book_id, commit=False)
            await database.insert_chapters(db, book_id, chapters, commit=False)

            chapter_rows = await database.list_chapters(db, book_id)
            for ch_row, paras in zip(chapter_rows, parsed_paragraphs):
                if paras:
                    await database.insert_paragraphs(db, book_id, ch_row["id"], paras, commit=False)

            await database.relink_paragraph_records(db, book_id, paragraph_links)

            media_dir = book_media_dir(Path(PDF_MEDIA_DIR), book_id)
            for ch_row, (_, media) in zip(chapter_rows, staged_media):
                for item in media:
                    item["file_path"] = str(media_dir / Path(item["file_path"]).name)
                if media:
                    await database.insert_chapter_media(db, book_id, ch_row["id"], media, commit=False)
            await db.commit()
        except Exception as exc:
            await db.rollback()
            restore_book_media_from_backup(book_id, Path(temp_dir))
            log.exception("PDF media metadata failed while reparsing book %s", book_id)
            raise HTTPException(status_code=500, detail="Failed to save extracted media") from exc

    return {"chapters_found": len(chapters)}


# ─────────────────────────────────────────────────────────────────────────────
# 5. Highlights, Bookmarks & Margin Annotations
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/books/{book_id}/highlights", tags=["highlights"])
async def save_highlight(book_id: int, req: HighlightCreate, db=Depends(get_db)):
    """Create a new color-coded text highlight (yellow=quote, green=word, pink=scene)."""
    chapter_row_id = await database.resolve_chapter_id(db, book_id, req.chapter_id)
    highlight_id = await database.insert_highlight(
        db, book_id, chapter_row_id, req.para_hash, req.color, req.selected_text, req.note
    )
    return {"id": highlight_id}


@app.get("/books/{book_id}/highlights", tags=["highlights"])
async def list_highlights(book_id: int, chapter: int | None = None, db=Depends(get_db)):
    """Return all highlights for a book, optionally filtered by chapter number."""
    return await database.list_highlights(db, book_id, chapter)


@app.delete("/books/{book_id}/highlights/{highlight_id}", tags=["highlights"])
async def delete_highlight(book_id: int, highlight_id: int, db=Depends(get_db)):
    """Delete a highlight by ID."""
    deleted = await database.delete_highlight(db, book_id, highlight_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Highlight not found")
    return {"ok": True, "message": "Highlight deleted"}


@app.post("/books/{book_id}/bookmarks", tags=["bookmarks"])
async def create_bookmark(book_id: int, req: BookmarkCreate, db=Depends(get_db)):
    """Save a reading position bookmark at a specific chapter and page."""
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
    """Check if a bookmark exists for a chapter + page combination."""
    bm = await database.get_bookmark(db, book_id, chapter, page)
    return {"bookmarked": bm is not None, "bookmark": bm}


@app.post("/books/{book_id}/annotations", tags=["annotations"])
async def create_annotation(book_id: int, req: AnnotationCreate, db=Depends(get_db)):
    """Save a margin note and/or emoji reaction anchored to a paragraph hash."""
    chapter_row_id = await database.resolve_chapter_id(db, book_id, req.chapter_id)
    ann_id = await database.insert_annotation(
        db, book_id, req.para_hash, chapter_row_id or req.chapter_id,
        req.note_text, req.emojis
    )
    return {"id": ann_id}


@app.get("/books/{book_id}/annotations", tags=["annotations"])
async def list_annotations(book_id: int, db=Depends(get_db)):
    """Return all paragraph annotations for a book."""
    return await database.list_annotations(db, book_id)


@app.delete("/books/{book_id}/annotations/{annotation_id}", tags=["annotations"])
async def delete_annotation(book_id: int, annotation_id: int, db=Depends(get_db)):
    """Delete an annotation by ID."""
    deleted = await database.delete_annotation(db, book_id, annotation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Annotation not found")
    return {"ok": True, "id": annotation_id}


@app.delete("/books/{book_id}/annotations/para/{para_hash}", tags=["annotations"])
async def delete_annotation_by_hash(book_id: int, para_hash: str, db=Depends(get_db)):
    """Delete an annotation by paragraph hash."""
    deleted = await database.delete_annotation_by_hash(db, book_id, para_hash)
    return {"ok": True, "para_hash": para_hash, "deleted": deleted}


# ─────────────────────────────────────────────────────────────────────────────
# 6. AI Scene Visualizer
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/visualize", response_model=VisualizeResponse, tags=["visualizer"])
async def visualize_scene(req: VisualizeRequest, db=Depends(get_db)):
    """
    Generate or retrieve an AI image visualization for a passage.
    Synthesizes context via LLM Art Director, executes image rendering, and caches in SQLite.
    """
    try:
        res = await image_service.visualize_passage(
            db, req.book_id, req.selected_text, req.para_hash, req.mode
        )
        return {
            "image_url": res["image_url"],
            "prompt": res["prompt"],
            "mode": res["mode"],
            "para_hash": res["para_hash"],
        }
    except Exception as e:
        log.error("Failed to generate visual scene: %s", e)
        raise HTTPException(status_code=500, detail=f"Failed to generate visualization: {str(e)}")


@app.post("/books/{book_id}/chapters/{chapter_num}/auto-visualize", tags=["visualizer"])
@app.post("/books/{book_id}/chapters/{chapter_num}/suggest-visuals", tags=["visualizer"])
async def auto_visualize_chapter(book_id: int, chapter_num: int, db=Depends(get_db)):
    """
    Scan a chapter when reader navigates to it, automatically pick top 1-2 scene moments,
    generate visuals, and cache them in SQLite.
    """
    try:
        visuals = await image_service.auto_visualize_chapter(db, book_id, chapter_num)
        return {"images": visuals}
    except Exception as e:
        log.error("Failed auto chapter visualization: %s", e)
        return {"images": []}


@app.get("/books/{book_id}/chapters/{chapter_num}/visuals", tags=["visualizer"])
async def list_chapter_visuals(book_id: int, chapter_num: int, db=Depends(get_db)):
    """Return cached scene visuals for a chapter."""
    images = await database.list_chapter_images(db, book_id, chapter_num)
    return {"images": images}


# ─────────────────────────────────────────────────────────────────────────────
# 7. Word Deck & Spaced Repetition (FSRS)
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/word/define", response_model=WordCard, tags=["vocabulary"])
async def define_word(req: WordDefineRequest, db=Depends(get_db)):
    """
    Look up context-aware definition and part of speech for a word,
    storing it as a flashcard in the Word Deck. Uses `ai_cache` to prevent duplicate API hits.
    """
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
        except Exception:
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
    """Update FSRS memory scheduling metrics after a review pass."""
    await database.update_word_fsrs(db, word_id, req.model_dump())
    return {"ok": True, "id": word_id}


@app.delete("/words/{word_id}", tags=["vocabulary"])
async def delete_word(word_id: int, db=Depends(get_db)):
    """Delete a word card from the Word Deck."""
    deleted = await database.delete_word_card(db, word_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Word card not found")
    return {"ok": True, "id": word_id}


@app.get("/books/{book_id}/words", response_model=List[WordCard], tags=["vocabulary"])
async def list_word_cards(book_id: int, db=Depends(get_db)):
    """Return all flashcards in the Word Deck for a book."""
    return await database.list_word_cards(db, book_id)


# ─────────────────────────────────────────────────────────────────────────────
# 8. Linguistic Quiz Engine
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/quiz/generate", response_model=QuizResponse, tags=["ai"])
async def generate_quiz(req: QuizGenerateRequest, db=Depends(get_db)):
    """
    Generate a 10-12 question pedagogical quiz across 5 archetypes:
    (Word Nuance, Real-World Communication, Diction Upgrade, Natural Collocation, Subtext & Rhetoric).
    Results are cached in SQLite `ai_cache`.
    """
    cache_key = f"quiz_v2_ch_{req.book_id}_{req.chapter_id}"
    cached = await database.get_ai_cache(db, cache_key)
    if isinstance(cached, dict) and "questions" in cached and len(cached["questions"]) > 0:
        return cached

    chapter = await database.get_chapter_text(db, req.book_id, req.chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    chapter_row_id = await database.resolve_chapter_id(db, req.book_id, req.chapter_id)
    words_raw = await database.list_word_cards(db, req.book_id)
    vocab = [w["word"] for w in words_raw if w["chapter_id"] == chapter_row_id]

    provider = get_provider()
    words_str = ", ".join(vocab) if vocab else "none"
    chapter_excerpt = chapter['text_content'][:14000]
    prompt = (
        "You are an expert literary linguist and communication coach. Your mission is to generate a comprehensive "
        "10 to 12 question quiz based on the chapter's vocabulary, literary prose, and communicative nuances.\n"
        "IMPORTANT: Do NOT ask basic plot trivia (e.g. 'What happened on page 3?'). Instead, focus entirely on building "
        "vocabulary, diction precision, emotional subtext, natural collocations, and practical communication skills "
        "inspired by the chapter's text.\n\n"
        "Distribute the 10 to 12 questions across these 5 archetypes:\n"
        "1. 'Word Nuance': Subtle shades of meaning, tone, and emotional color of words used in the text.\n"
        "2. 'Real-World Communication': How to translate descriptive phrasing or conversational tactics into modern workplace/social communication.\n"
        "3. 'Diction Upgrade': Replacing basic words with evocative literary alternatives found in the text.\n"
        "4. 'Natural Collocation': Fill-in-the-blank or natural phrasing pairings in sophisticated English.\n"
        "5. 'Subtext & Rhetoric': Decoding unsaid intentions, subtext, diplomatic deflections, and rhetorical devices.\n\n"
        f"Target Vocabulary words from reader's deck: {words_str}\n\n"
        f"Chapter text (excerpt):\n{chapter_excerpt}\n\n"
        "Return strictly JSON with this exact structure:\n"
        "{\n"
        '  "questions": [\n'
        '    {\n'
        '      "question": "Engaging question text...",\n'
        '      "category": "Word Nuance",\n'
        '      "target_word": "specific_word",\n'
        '      "type": "mcq",\n'
        '      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],\n'
        '      "answer": "A) ...",\n'
        '      "explanation": "Clear explanation of the vocabulary/communication principle and how to apply it in speech/writing."\n'
        '    }\n'
        '  ]\n'
        "}"
    )
    try:
        result = await provider.generate_json(prompt)
        if isinstance(result, dict) and "questions" in result:
            await database.set_ai_cache(db, cache_key, "quiz", result)
            return result
        empty_res = {"questions": []}
        await database.set_ai_cache(db, cache_key, "quiz", empty_res)
        return empty_res
    except Exception as e:
        log.error("Quiz generation error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")


@app.post("/quiz/submit", tags=["ai"])
async def submit_quiz(req: QuizSubmitRequest, db=Depends(get_db)):
    """Record user chapter quiz score and answer choices in SQLite."""
    chapter_row_id = await database.resolve_chapter_id(db, req.book_id, req.chapter_id)
    result_id = await database.insert_quiz_result(
        db, req.book_id, chapter_row_id or req.chapter_id,
        req.score, req.total, req.answers
    )
    return {"id": result_id, "ok": True, "score": req.score, "total": req.total}


@app.get("/books/{book_id}/chapters/{chapter_id}/quiz-results", tags=["ai"])
async def get_chapter_quiz_results(book_id: int, chapter_id: int, db=Depends(get_db)):
    """Return historical quiz attempts and scores for a chapter."""
    chapter_row_id = await database.resolve_chapter_id(db, book_id, chapter_id)
    return await database.list_quiz_results(db, book_id, chapter_row_id or chapter_id)


# ─────────────────────────────────────────────────────────────────────────────
# 9. Cultural Slang & Idiom Scanner
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/slang/scan", response_model=SlangResponse, tags=["ai"])
async def scan_slang(req: SlangScanRequest, db=Depends(get_db)):
    """
    Scan a chapter for culturally-loaded idioms, slang, and figurative language.
    Results are cached in SQLite `ai_cache`.
    """
    cache_key = f"slang_v2_ch_{req.book_id}_{req.chapter_id}"
    cached = await database.get_ai_cache(db, cache_key)
    if isinstance(cached, dict) and "phrases" in cached and len(cached["phrases"]) > 0:
        return cached

    chapter = await database.get_chapter_text(db, req.book_id, req.chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    provider = get_provider()
    chapter_excerpt = chapter['text_content'][:14000]
    prompt = (
        "You are an expert in literary linguistics, idioms, cultural slang, and modern communication.\n"
        "Scan the following chapter excerpt for 4 to 8 distinctive idioms, figures of speech, colloquialisms, or cultural expressions.\n\n"
        f"Chapter text excerpt:\n{chapter_excerpt}\n\n"
        "For EACH idiom/phrase found, provide rich contextual data in JSON with this exact structure:\n"
        "{\n"
        '  "phrases": [\n'
        "    {\n"
        '      "phrase": "the exact idiom or phrase",\n'
        '      "literal_meaning": "what the literal words mean mechanically",\n'
        '      "actual_meaning": "the intended figurative meaning, subtle nuance, and emotional tone",\n'
        '      "tone_tag": "one of: 💼 Workplace & Persuasion | 🎭 Humorous & Sarcastic | 🏛️ Literary & Classical | 💬 Casual Everyday | 🇬🇧 British Colloquial | 🇺🇸 American Slang",\n'
        '      "modern_equivalent": "how modern everyday speakers express this exact thought simply",\n'
        '      "origin_story": "1-2 sentence fascinating historical etymology or origin story explaining where this phrase came from",\n'
        '      "best_use_case": "practical tip on social etiquette and when to use or avoid this phrase in conversation or writing",\n'
        '      "examples": ["Realistic example sentence 1", "Realistic example sentence 2"],\n'
        '      "challenge": {\n'
        '        "scenario": "A concise real-world scenario where a speaker needs to choose the right reaction or phrase",\n'
        '        "options": ["Option A", "Option B", "Option C"],\n'
        '        "correct_index": 0,\n'
        '        "explanation": "Why this option is the most natural and accurate usage."\n'
        "      }\n"
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Return ONLY valid JSON matching this schema."
    )
    try:
        result = await provider.generate_json(prompt)
        if isinstance(result, dict) and "phrases" in result and len(result["phrases"]) > 0:
            await database.set_ai_cache(db, cache_key, "slang", result)
            return result
        empty_res = {"phrases": []}
        await database.set_ai_cache(db, cache_key, "slang", empty_res)
        return empty_res
    except Exception as e:
        log.error("Slang scan error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# 10. Character & World Wiki Gallery
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/books/{book_id}/gallery", response_model=List[GalleryEntityRecord], tags=["gallery"])
async def list_gallery(book_id: int, db=Depends(get_db)):
    """Return all saved character and world wiki cards for a book."""
    return await database.list_gallery_entities(db, book_id)


@app.post("/gallery/generate-bio", tags=["gallery"])
async def generate_bio(req: GalleryBioRequest, db=Depends(get_db)):
    """Synthesize a concise character background bio from excerpt text."""
    bio = await image_service.generate_entity_bio(req.entity_name, req.context_text)
    return {"entity_name": req.entity_name, "bio": bio}


@app.post("/gallery/add", response_model=dict, tags=["gallery"])
async def add_gallery_entity(req: GalleryAddRequest, db=Depends(get_db)):
    """Upsert a character or world entity card into the book's Gallery."""
    entity_id = await database.upsert_gallery_entity(
        db,
        book_id=req.book_id,
        entity_name=req.entity_name,
        entity_type=req.entity_type,
        image_path=req.image_url,
        para_hash=req.para_hash,
        bio=req.bio,
    )
    return {"id": entity_id, "ok": True}


@app.delete("/gallery/{entity_id}", tags=["gallery"])
async def delete_gallery_entity(entity_id: int, db=Depends(get_db)):
    """Delete a character or world entity card from the Gallery."""
    ok = await database.delete_gallery_entity(db, entity_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Entity not found")
    return {"ok": True, "id": entity_id}


# ─────────────────────────────────────────────────────────────────────────────
# 11. RAG-Powered Companion Chatbot
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse, tags=["ai"])
async def chat(req: ChatRequest, db=Depends(get_db)):
    """
    RAG-grounded Reading Companion Chatbot:
      1. Performs vector search across `docs_vec` via `sqlite-vec` for semantically relevant passages.
      2. Anchors system context with active chapter opening excerpts.
      3. Injects conversation thread history into LLM prompt.
      4. Saves user query and assistant response in SQLite `chat_history`.
    """
    book = await database.get_book(db, req.book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    history = await database.get_chat_history(db, req.book_id, req.session_id)
    chapter_num = req.chapter_num or book.get("progress_chapter", 1) or 1
    chapter = await database.get_chapter_text(db, req.book_id, chapter_num)
    chapter_title = chapter.get("title", f"Chapter {chapter_num}") if chapter else f"Chapter {chapter_num}"

    # Semantic vector retrieval
    retrieved_chunks = await rag.search_vector_chunks(db, req.book_id, req.message, limit=4)
    context_str = ""
    if retrieved_chunks:
        context_blocks = [f"[{i+1}] {c['text']}" for i, c in enumerate(retrieved_chunks)]
        context_str = "\n\nRELEVANT BOOK PASSAGES (RAG RETRIEVED):\n" + "\n\n".join(context_blocks)

    chapter_anchor = ""
    if chapter and chapter.get("text_content"):
        chapter_anchor = f"\n\nCURRENT CHAPTER ({chapter_title}) OPENING CONTEXT:\n{chapter['text_content'][:2500]}"

    system_prompt = (
        f'You are PageMind, a warm, intelligent reading companion for the book "{book["title"]}" by {book.get("author", "Unknown")}.\n'
        f'The user is currently reading Chapter {chapter_num}: "{chapter_title}".\n'
        f'{chapter_anchor}'
        f'{context_str}\n\n'
        "Instructions:\n"
        "- Answer the user's question accurately using the relevant book passages and your literary knowledge.\n"
        "- Format your answer cleanly with markdown (bold key names, use bullet points for lists, clear paragraphs).\n"
        "- Be warm, engaging, and concise (2-4 paragraphs maximum).\n"
        "- If referencing book details, explain them naturally.\n"
        "- Do not spoil major unread plot points unless explicitly asked."
    )

    messages = [
        {"role": "user" if m["role"] == "user" else "assistant", "content": m["content"]}
        for m in history
    ]
    messages.append({"role": "user", "content": req.message})

    await database.insert_chat_message(db, req.book_id, req.session_id, "user", req.message)

    provider = get_provider()
    try:
        reply = await provider.chat(messages, system=system_prompt)
    except Exception as e:
        log.error("Chatbot provider error: %s", e)
        raise HTTPException(status_code=502, detail=f"AI Provider error: {e}")

    await database.insert_chat_message(db, req.book_id, req.session_id, "assistant", reply)
    return {"role": "assistant", "content": reply}


@app.get("/books/{book_id}/chat/{session_id}", tags=["ai"])
async def get_chat_history(book_id: int, session_id: str, db=Depends(get_db)):
    """Retrieve chronological chat history for a session."""
    return await database.get_chat_history(db, book_id, session_id)


@app.delete("/books/{book_id}/chat/{session_id}", tags=["ai"])
async def delete_chat_session(book_id: int, session_id: str, db=Depends(get_db)):
    """Delete all chat history messages for a specific session."""
    deleted = await database.delete_chat_history(db, book_id, session_id)
    return {"ok": True, "deleted": deleted}


# ─────────────────────────────────────────────────────────────────────────────
# 12. AI Provider Settings & Health
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/settings/ai", response_model=AISettingsResponse, tags=["settings"])
async def get_ai_settings():
    """Retrieve active AI provider status with secret keys safely masked."""
    return get_provider_info()


@app.post("/settings/ai", response_model=AISettingsResponse, tags=["settings"])
async def update_ai_settings(req: AISettingsRequest):
    """Dynamically switch or update the active AI provider configuration at runtime."""
    cfg = req.model_dump(exclude_none=True)
    try:
        set_provider(cfg)
        return get_provider_info()
    except Exception as e:
        log.error("Failed to update AI provider: %s", e)
        raise HTTPException(status_code=400, detail=f"Invalid AI configuration: {e}")


@app.get("/health", tags=["system"])
async def health():
    """System health check endpoint."""
    return {"status": "ok", "service": "pagemind-api"}
