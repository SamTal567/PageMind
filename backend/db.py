"""
PageMind — SQLite database initialisation and CRUD helpers.
All functions are async (aiosqlite).
"""
from __future__ import annotations
import os
import json
import aiosqlite
import sqlite_vec
from typing import Optional, List

DB_PATH = os.getenv("DB_PATH", "./pagemind.db")


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DB_PATH, check_same_thread=False)
    await db.enable_load_extension(True)
    await db.load_extension(sqlite_vec.loadable_path())
    await db.enable_load_extension(False)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db() -> None:
    """Create all tables if they don't exist."""
    async with aiosqlite.connect(DB_PATH, check_same_thread=False) as db:
        await db.enable_load_extension(True)
        await db.load_extension(sqlite_vec.loadable_path())
        await db.enable_load_extension(False)
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")

        await db.executescript("""
            CREATE TABLE IF NOT EXISTS books (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                title           TEXT NOT NULL,
                author          TEXT,
                cover_url       TEXT,
                file_path       TEXT NOT NULL,
                epub_path       TEXT,
                added_at        TEXT NOT NULL DEFAULT (datetime('now')),
                last_read_at    TEXT,
                progress_chapter INTEGER NOT NULL DEFAULT 0,
                progress_para   INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS chapters (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id      INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                number       INTEGER NOT NULL,
                title        TEXT,
                start_page   INTEGER NOT NULL DEFAULT 0,
                text_content TEXT NOT NULL DEFAULT '',
                word_count   INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS chapter_media (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id          INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id       INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
                media_type       TEXT NOT NULL CHECK(media_type IN ('image','table')),
                source_page      INTEGER NOT NULL,
                page_order       INTEGER NOT NULL,
                after_para_index INTEGER NOT NULL,
                bbox_json        TEXT NOT NULL,
                file_path        TEXT NOT NULL,
                width            INTEGER NOT NULL,
                height           INTEGER NOT NULL,
                caption          TEXT,
                content_hash     TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS highlights (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id       INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id    INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
                para_hash     TEXT NOT NULL,
                color         TEXT NOT NULL CHECK(color IN ('yellow','green','pink')),
                selected_text TEXT NOT NULL,
                note          TEXT,
                created_at    TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS word_deck (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id       INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id    INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
                word          TEXT NOT NULL,
                definition    TEXT NOT NULL,
                part_of_speech TEXT,
                book_sentence TEXT NOT NULL,
                examples      TEXT NOT NULL DEFAULT '[]',
                correct_count INTEGER NOT NULL DEFAULT 0,
                wrong_count   INTEGER NOT NULL DEFAULT 0,
                due           TEXT,
                stability     REAL NOT NULL DEFAULT 0,
                difficulty    REAL NOT NULL DEFAULT 0,
                elapsed_days  INTEGER NOT NULL DEFAULT 0,
                scheduled_days INTEGER NOT NULL DEFAULT 0,
                reps          INTEGER NOT NULL DEFAULT 0,
                lapses        INTEGER NOT NULL DEFAULT 0,
                state         INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS annotations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id    INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                para_hash  TEXT NOT NULL,
                chapter_id INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
                note_text  TEXT,
                emojis     TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS images (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id    INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                para_hash  TEXT NOT NULL,
                mode       TEXT NOT NULL,
                prompt     TEXT NOT NULL,
                file_path  TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS gallery (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id          INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                entity_name      TEXT NOT NULL,
                entity_type      TEXT NOT NULL DEFAULT 'character',
                image_path       TEXT NOT NULL,
                appearances_json TEXT NOT NULL DEFAULT '[]',
                bio              TEXT,
                created_at       TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS quiz_results (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id      INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id   INTEGER REFERENCES chapters(id) ON DELETE SET NULL,
                score        INTEGER NOT NULL,
                total        INTEGER NOT NULL,
                answers_json TEXT NOT NULL DEFAULT '[]',
                taken_at     TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS chapter_visuals (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id      INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_num  INTEGER NOT NULL,
                visuals_json TEXT NOT NULL DEFAULT '[]',
                created_at   TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(book_id, chapter_num)
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_num INTEGER NOT NULL,
                page_number INTEGER NOT NULL DEFAULT 0,
                label       TEXT,
                created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(book_id, chapter_num, page_number)
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id         INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                session_id      TEXT NOT NULL,
                role            TEXT NOT NULL CHECK(role IN ('user','assistant','system')),
                content         TEXT NOT NULL,
                tool_calls_json TEXT,
                created_at      TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS paragraphs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                chapter_id  INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
                para_index  INTEGER NOT NULL,
                para_hash   TEXT NOT NULL,
                text        TEXT NOT NULL,
                block_type  TEXT NOT NULL DEFAULT 'paragraph',
                block_level INTEGER,
                list_kind   TEXT,
                list_marker TEXT,
                label       TEXT,
                source_page INTEGER
            );

            CREATE TABLE IF NOT EXISTS ai_cache (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                cache_key     TEXT NOT NULL UNIQUE,
                feature_type  TEXT NOT NULL,
                response_json TEXT NOT NULL DEFAULT '{}',
                created_at    TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_paragraphs_hash ON paragraphs(book_id, para_hash);
            CREATE INDEX IF NOT EXISTS idx_annotations_hash ON annotations(book_id, para_hash);
            CREATE INDEX IF NOT EXISTS idx_highlights_chap ON highlights(book_id, chapter_id);
            CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(book_id, session_id);
            CREATE INDEX IF NOT EXISTS idx_chapter_media_order
                ON chapter_media(book_id, chapter_id, after_para_index, page_order);
            CREATE INDEX IF NOT EXISTS idx_chapter_media_hash
                ON chapter_media(book_id, content_hash);
        """)
        
        # Create virtual table for vector embeddings (1536 dim for OpenAI text-embedding-3-small)
        await db.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS docs_vec 
            USING vec0(
                para_hash TEXT KEY,
                book_id INTEGER,
                embedding float[1536]
            );
        """)

        columns = await (await db.execute("PRAGMA table_info(paragraphs)")).fetchall()
        existing_columns = {row[1] for row in columns}
        semantic_columns = {
            "block_type": "TEXT NOT NULL DEFAULT 'paragraph'",
            "block_level": "INTEGER",
            "list_kind": "TEXT",
            "list_marker": "TEXT",
            "label": "TEXT",
            "source_page": "INTEGER",
        }
        for name, definition in semantic_columns.items():
            if name not in existing_columns:
                await db.execute(f"ALTER TABLE paragraphs ADD COLUMN {name} {definition}")
        await db.commit()

        # ── Safe migrations for existing databases ──────────────────────────
        # Add response_json column to ai_cache if it was created without it
        try:
            await db.execute("ALTER TABLE ai_cache ADD COLUMN response_json TEXT NOT NULL DEFAULT '{}'")
            await db.commit()
        except Exception:
            pass  # Column already exists

        # Add created_at column to gallery if it was created without it
        try:
            await db.execute("ALTER TABLE gallery ADD COLUMN created_at TEXT NOT NULL DEFAULT (datetime('now'))")
            await db.commit()
        except Exception:
            pass  # Column already exists


# ─── Books ────────────────────────────────────────────────────────────────────

async def insert_book(db: aiosqlite.Connection, title: str, author: Optional[str],
                      file_path: str, cover_url: Optional[str] = None,
                      commit: bool = True) -> int:
    cur = await db.execute(
        "INSERT INTO books (title, author, file_path, cover_url) VALUES (?,?,?,?)",
        (title, author, file_path, cover_url),
    )
    if commit:
        await db.commit()
    return cur.lastrowid


async def list_books(db: aiosqlite.Connection) -> List[dict]:
    cur = await db.execute("SELECT * FROM books ORDER BY added_at DESC")
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_book(db: aiosqlite.Connection, book_id: int) -> Optional[dict]:
    cur = await db.execute("SELECT * FROM books WHERE id=?", (book_id,))
    row = await cur.fetchone()
    return dict(row) if row else None


async def update_book(db: aiosqlite.Connection, book_id: int, title: Optional[str] = None, author: Optional[str] = None) -> None:
    if title and author:
        await db.execute("UPDATE books SET title=?, author=? WHERE id=?", (title, author, book_id))
    elif title:
        await db.execute("UPDATE books SET title=? WHERE id=?", (title, book_id))
    elif author:
        await db.execute("UPDATE books SET author=? WHERE id=?", (author, book_id))
    await db.commit()


async def update_book_progress(db: aiosqlite.Connection, book_id: int,
                                chapter: int, para: int) -> None:
    await db.execute(
        "UPDATE books SET progress_chapter=?, progress_para=?, last_read_at=datetime('now') WHERE id=?",
        (chapter, para, book_id),
    )
    await db.commit()






async def delete_book(db: aiosqlite.Connection, book_id: int) -> None:
    # Get book to find file paths
    cur = await db.execute("SELECT file_path, epub_path FROM books WHERE id=?", (book_id,))
    row = await cur.fetchone()
    
    if row:
        # Delete files from disk
        if row["file_path"] and os.path.exists(row["file_path"]):
            try:
                os.remove(row["file_path"])
            except OSError:
                pass
        if row["epub_path"] and os.path.exists(row["epub_path"]):
            try:
                os.remove(row["epub_path"])
            except OSError:
                pass
                
        # Delete generated images directory for this book
        images_dir = os.path.join(os.getenv("STORAGE_PATH", "./storage"), "images", str(book_id))
        if os.path.exists(images_dir):
            import shutil
            try:
                shutil.rmtree(images_dir)
            except OSError:
                pass

    # Delete from virtual tables (which don't support foreign key cascades)
    try:
        await db.execute("DELETE FROM docs_vec WHERE book_id=?", (book_id,))
    except Exception:
        pass

    # Delete from database (cascades to other tables)
    await db.execute("DELETE FROM books WHERE id=?", (book_id,))
    await db.commit()


# ─── Chapters ─────────────────────────────────────────────────────────────────

async def insert_chapters(db: aiosqlite.Connection, book_id: int, chapters: list,
                          commit: bool = True) -> None:
    """Bulk-insert parsed chapters."""
    await db.executemany(
        "INSERT INTO chapters (book_id, number, title, start_page, text_content, word_count) VALUES (?,?,?,?,?,?)",
        [
            (book_id, ch["number"], ch.get("title"), ch["start_page"],
             ch["text_content"], ch.get("word_count", len(ch["text_content"].split())))
            for ch in chapters
        ],
    )
    if commit:
        await db.commit()


async def list_chapters(db: aiosqlite.Connection, book_id: int) -> List[dict]:
    cur = await db.execute(
        "SELECT id, book_id, number, title, start_page, word_count FROM chapters WHERE book_id=? ORDER BY number",
        (book_id,),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_chapter_text(db: aiosqlite.Connection, book_id: int, chapter_num: int) -> Optional[dict]:
    cur = await db.execute(
        "SELECT * FROM chapters WHERE book_id=? AND number=?",
        (book_id, chapter_num),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


async def resolve_chapter_id(db: aiosqlite.Connection, book_id: int, chapter_num: int) -> Optional[int]:
    """Convert a chapter number to its database row ID. Returns None if not found."""
    cur = await db.execute(
        "SELECT id FROM chapters WHERE book_id=? AND number=?",
        (book_id, chapter_num),
    )
    row = await cur.fetchone()
    return row["id"] if row else None


async def insert_chapter_media(db: aiosqlite.Connection, book_id: int,
                               chapter_id: int, media: list[dict],
                               commit: bool = True) -> None:
    """Bulk-insert finalized media for a chapter."""
    await db.executemany(
        """INSERT INTO chapter_media
           (book_id, chapter_id, media_type, source_page, page_order,
            after_para_index, bbox_json, file_path, width, height, caption, content_hash)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        [
            (
                book_id,
                chapter_id,
                item["media_type"],
                item["source_page"],
                item["page_order"],
                item["after_para_index"],
                json.dumps(item["bbox"]),
                item["file_path"],
                item["width"],
                item["height"],
                item.get("caption"),
                item["content_hash"],
            )
            for item in media
        ],
    )
    if commit:
        await db.commit()


async def list_chapter_media(db: aiosqlite.Connection, book_id: int,
                             chapter_id: int) -> List[dict]:
    cur = await db.execute(
        """SELECT * FROM chapter_media
           WHERE book_id=? AND chapter_id=?
           ORDER BY after_para_index, source_page, page_order""",
        (book_id, chapter_id),
    )
    rows = await cur.fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["bbox"] = json.loads(item.pop("bbox_json"))
        result.append(item)
    return result


async def delete_chapter_media(db: aiosqlite.Connection, book_id: int) -> None:
    """Delete all media metadata for one book without affecting its chapters."""
    await db.execute("DELETE FROM chapter_media WHERE book_id=?", (book_id,))
    await db.commit()


async def delete_chapters(db: aiosqlite.Connection, book_id: int,
                          commit: bool = True) -> None:
    """Delete all chapters for a book (used by reparse)."""
    await db.execute("DELETE FROM paragraphs WHERE book_id=?", (book_id,))
    await db.execute("DELETE FROM chapter_media WHERE book_id=?", (book_id,))
    await db.execute("DELETE FROM chapters WHERE book_id=?", (book_id,))
    if commit:
        await db.commit()


async def capture_paragraph_links(db: aiosqlite.Connection, book_id: int) -> list[dict]:
    """Capture user records that can be re-anchored after a chapter reparse."""
    cur = await db.execute(
        """SELECT 'highlights' AS record_type, h.id AS record_id,
                  c.number AS chapter_number, h.para_hash
           FROM highlights h
           JOIN chapters c ON c.id = h.chapter_id
           WHERE h.book_id=?
           UNION ALL
           SELECT 'annotations' AS record_type, a.id AS record_id,
                  c.number AS chapter_number, a.para_hash
           FROM annotations a
           JOIN chapters c ON c.id = a.chapter_id
           WHERE a.book_id=?""",
        (book_id, book_id),
    )
    return [dict(row) for row in await cur.fetchall()]


async def relink_paragraph_records(db: aiosqlite.Connection, book_id: int,
                                   links: list[dict]) -> None:
    """Relink captured records only when the same paragraph survives in the same chapter."""
    for link in links:
        cur = await db.execute(
            """SELECT c.id
               FROM chapters c
               JOIN paragraphs p ON p.chapter_id = c.id AND p.book_id = c.book_id
               WHERE c.book_id=? AND c.number=? AND p.para_hash=?
               LIMIT 1""",
            (book_id, link["chapter_number"], link["para_hash"]),
        )
        chapter = await cur.fetchone()
        if chapter is None:
            continue
        table = link["record_type"]
        if table not in {"highlights", "annotations"}:
            raise ValueError("Unsupported paragraph-link record type")
        await db.execute(
            f"UPDATE {table} SET chapter_id=? WHERE id=? AND book_id=?",
            (chapter["id"], link["record_id"], book_id),
        )


# ─── Paragraphs ───────────────────────────────────────────────────────────────

async def insert_paragraphs(db: aiosqlite.Connection, book_id: int,
                             chapter_id: int, paragraphs: list,
                             commit: bool = True) -> None:
    """Bulk-insert parsed paragraph chunks for a chapter."""
    await db.executemany(
        """INSERT INTO paragraphs
           (book_id, chapter_id, para_index, para_hash, text, block_type,
            block_level, list_kind, list_marker, label, source_page)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        [
            (
                book_id,
                chapter_id,
                p["index"],
                p["para_hash"],
                p["text"],
                p.get("type", "paragraph"),
                p.get("level"),
                p.get("list_kind"),
                p.get("marker"),
                p.get("label"),
                p.get("page"),
            )
            for p in paragraphs
        ],
    )
    if commit:
        await db.commit()


async def list_paragraphs(db: aiosqlite.Connection, book_id: int,
                           chapter_id: int) -> List[dict]:
    cur = await db.execute(
        "SELECT * FROM paragraphs WHERE book_id=? AND chapter_id=? ORDER BY para_index",
        (book_id, chapter_id),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_paragraph_with_context(db: aiosqlite.Connection, book_id: int,
                                      para_hash: str) -> Optional[dict]:
    """
    Fetch target paragraph and surrounding paragraphs (para_index - 1, para_index + 1)
    to build rich context for AI visualizer.
    """
    cur = await db.execute(
        "SELECT * FROM paragraphs WHERE book_id=? AND para_hash=?",
        (book_id, para_hash),
    )
    row = await cur.fetchone()
    if not row:
        return None
    
    target = dict(row)
    chapter_id = target["chapter_id"]
    para_index = target["para_index"]

    cur_context = await db.execute(
        """SELECT para_hash, para_index, text FROM paragraphs 
           WHERE book_id=? AND chapter_id=? AND para_index BETWEEN ? AND ?
           ORDER BY para_index""",
        (book_id, chapter_id, max(0, para_index - 1), para_index + 1),
    )
    context_rows = await cur_context.fetchall()
    context_text = "\n\n".join([r["text"] for r in context_rows])

    return {
        "target": target,
        "context_text": context_text,
    }



# ─── AI Cache ─────────────────────────────────────────────────────────────────

async def get_ai_cache(db: aiosqlite.Connection, cache_key: str) -> Optional[dict]:
    """Return cached AI response or None."""
    cur = await db.execute(
        "SELECT response_json FROM ai_cache WHERE cache_key=?", (cache_key,)
    )
    row = await cur.fetchone()
    if row:
        return json.loads(row["response_json"])
    return None


async def set_ai_cache(db: aiosqlite.Connection, cache_key: str,
                        feature_type: str, response: dict) -> None:
    """Cache an AI response. Overwrites existing entry for same key."""
    await db.execute(
        "INSERT OR REPLACE INTO ai_cache (cache_key, feature_type, response_json) VALUES (?,?,?)",
        (cache_key, feature_type, json.dumps(response)),
    )
    await db.commit()


# ─── Highlights ───────────────────────────────────────────────────────────────

async def insert_highlight(db: aiosqlite.Connection, book_id: int, chapter_id: int,
                            para_hash: str, color: str, selected_text: str,
                            note: Optional[str] = None) -> int:
    cur = await db.execute(
        "INSERT INTO highlights (book_id, chapter_id, para_hash, color, selected_text, note) VALUES (?,?,?,?,?,?)",
        (book_id, chapter_id, para_hash, color, selected_text, note),
    )
    await db.commit()
    return cur.lastrowid


async def list_highlights(db: aiosqlite.Connection, book_id: int,
                           chapter_num: Optional[int] = None) -> List[dict]:
    """Return all highlights for a book, optionally filtered by chapter number."""
    if chapter_num is not None:
        cur = await db.execute(
            """SELECT h.* FROM highlights h
               JOIN chapters c ON h.chapter_id = c.id
               WHERE h.book_id=? AND c.number=?
               ORDER BY h.created_at""",
            (book_id, chapter_num),
        )
    else:
        cur = await db.execute(
            "SELECT * FROM highlights WHERE book_id=? ORDER BY created_at",
            (book_id,),
        )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def delete_highlight(db: aiosqlite.Connection, book_id: int, highlight_id: int) -> bool:
    """Delete a highlight by ID."""
    cur = await db.execute(
        "DELETE FROM highlights WHERE id=? AND book_id=?",
        (highlight_id, book_id),
    )
    await db.commit()
    return cur.rowcount > 0



# ─── Word Deck ────────────────────────────────────────────────────────────────

async def insert_word_card(db: aiosqlite.Connection, book_id: int, chapter_id: int,
                            word: str, definition: str, part_of_speech: Optional[str],
                            book_sentence: str, examples: list) -> int:
    cur = await db.execute("SELECT id FROM word_deck WHERE book_id=? AND lower(word)=lower(?)", (book_id, word.strip()))
    row = await cur.fetchone()
    if row:
        word_id = row["id"]
        await db.execute(
            """UPDATE word_deck SET
               chapter_id = ?,
               definition = ?,
               part_of_speech = ?,
               book_sentence = ?,
               examples = ?
               WHERE id = ?""",
            (chapter_id, definition, part_of_speech, book_sentence, json.dumps(examples), word_id),
        )
        await db.commit()
        return word_id
    else:
        cur = await db.execute(
            """INSERT INTO word_deck
               (book_id, chapter_id, word, definition, part_of_speech, book_sentence, examples)
               VALUES (?,?,?,?,?,?,?)""",
            (book_id, chapter_id, word, definition, part_of_speech,
             book_sentence, json.dumps(examples)),
        )
        await db.commit()
        return cur.lastrowid


async def list_word_cards(db: aiosqlite.Connection, book_id: int) -> List[dict]:
    cur = await db.execute(
        "SELECT * FROM word_deck WHERE book_id=? ORDER BY id DESC", (book_id,)
    )
    rows = await cur.fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["examples"] = json.loads(d["examples"])
        result.append(d)
    return result


async def update_word_score(db: aiosqlite.Connection, word_id: int, correct: bool) -> None:
    col = "correct_count" if correct else "wrong_count"
    await db.execute(f"UPDATE word_deck SET {col}={col}+1 WHERE id=?", (word_id,))
    await db.commit()


async def update_word_fsrs(db: aiosqlite.Connection, word_id: int, fsrs_data: dict) -> None:
    """Update FSRS scheduling parameters for a word card after user review."""
    await db.execute(
        """UPDATE word_deck SET
           due = ?,
           stability = ?,
           difficulty = ?,
           elapsed_days = ?,
           scheduled_days = ?,
           reps = ?,
           lapses = ?,
           state = ?
           WHERE id = ?""",
        (
            fsrs_data.get("due"),
            fsrs_data.get("stability", 0),
            fsrs_data.get("difficulty", 0),
            fsrs_data.get("elapsed_days", 0),
            fsrs_data.get("scheduled_days", 0),
            fsrs_data.get("reps", 0),
            fsrs_data.get("lapses", 0),
            fsrs_data.get("state", 0),
            word_id,
        ),
    )
    await db.commit()


async def delete_word_card(db: aiosqlite.Connection, word_id: int) -> bool:
    """Delete a word card by ID."""
    cur = await db.execute("DELETE FROM word_deck WHERE id=?", (word_id,))
    await db.commit()
    return cur.rowcount > 0



# ─── Bookmarks ───────────────────────────────────────────────────────────────

async def insert_bookmark(db: aiosqlite.Connection, book_id: int,
                           chapter_num: int, page_number: int = 0,
                           label: Optional[str] = None) -> int:
    cur = await db.execute(
        """INSERT OR REPLACE INTO bookmarks (book_id, chapter_num, page_number, label)
           VALUES (?,?,?,?)""",
        (book_id, chapter_num, page_number, label),
    )
    await db.commit()
    return cur.lastrowid


async def list_bookmarks(db: aiosqlite.Connection, book_id: int) -> List[dict]:
    cur = await db.execute(
        "SELECT * FROM bookmarks WHERE book_id=? ORDER BY chapter_num, page_number",
        (book_id,),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def delete_bookmark(db: aiosqlite.Connection, bookmark_id: int) -> None:
    await db.execute("DELETE FROM bookmarks WHERE id=?", (bookmark_id,))
    await db.commit()


async def get_bookmark(db: aiosqlite.Connection, book_id: int,
                        chapter_num: int, page_number: int = 0) -> Optional[dict]:
    cur = await db.execute(
        "SELECT * FROM bookmarks WHERE book_id=? AND chapter_num=? AND page_number=?",
        (book_id, chapter_num, page_number),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


# ─── Annotations ──────────────────────────────────────────────────────────────

async def insert_annotation(db: aiosqlite.Connection, book_id: int, para_hash: str,
                              chapter_id: Optional[int], note_text: Optional[str],
                              emojis: list) -> int:
    cur = await db.execute(
        "SELECT id FROM annotations WHERE book_id=? AND para_hash=?",
        (book_id, para_hash),
    )
    row = await cur.fetchone()
    if row:
        if not note_text and not emojis:
            await db.execute("DELETE FROM annotations WHERE id=?", (row["id"],))
            await db.commit()
            return row["id"]
        else:
            await db.execute(
                "UPDATE annotations SET chapter_id=?, note_text=?, emojis=?, created_at=datetime('now') WHERE id=?",
                (chapter_id, note_text, json.dumps(emojis), row["id"]),
            )
            await db.commit()
            return row["id"]
    else:
        cur = await db.execute(
            "INSERT INTO annotations (book_id, para_hash, chapter_id, note_text, emojis) VALUES (?,?,?,?,?)",
            (book_id, para_hash, chapter_id, note_text, json.dumps(emojis)),
        )
        await db.commit()
        return cur.lastrowid


async def list_annotations(db: aiosqlite.Connection, book_id: int) -> List[dict]:
    cur = await db.execute(
        """SELECT a.*, 
                  p.text AS paragraph_text, 
                  p.para_index AS paragraph_index,
                  c.number AS chapter_num, 
                  c.title AS chapter_title
           FROM annotations a
           LEFT JOIN paragraphs p ON a.book_id = p.book_id AND a.para_hash = p.para_hash
           LEFT JOIN chapters c ON a.chapter_id = c.id
           WHERE a.book_id = ?
           ORDER BY a.created_at DESC""",
        (book_id,)
    )
    rows = await cur.fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["emojis"] = json.loads(d["emojis"]) if d.get("emojis") else []
        result.append(d)
    return result


async def delete_annotation(db: aiosqlite.Connection, book_id: int, annotation_id: int) -> bool:
    """Delete an annotation by ID."""
    cur = await db.execute(
        "DELETE FROM annotations WHERE id=? AND book_id=?",
        (annotation_id, book_id),
    )
    await db.commit()
    return cur.rowcount > 0


async def delete_annotation_by_hash(db: aiosqlite.Connection, book_id: int, para_hash: str) -> bool:
    """Delete an annotation by paragraph hash."""
    cur = await db.execute(
        "DELETE FROM annotations WHERE para_hash=? AND book_id=?",
        (para_hash, book_id),
    )
    await db.commit()
    return cur.rowcount > 0


# ─── Images ───────────────────────────────────────────────────────────────────

async def insert_image(db: aiosqlite.Connection, book_id: int, para_hash: str,
                        mode: str, prompt: str, file_path: str) -> int:
    cur = await db.execute(
        "INSERT INTO images (book_id, para_hash, mode, prompt, file_path) VALUES (?,?,?,?,?)",
        (book_id, para_hash, mode, prompt, file_path),
    )
    await db.commit()
    return cur.lastrowid


async def get_image_by_hash_mode(db: aiosqlite.Connection, book_id: int,
                                   para_hash: str, mode: str) -> Optional[dict]:
    cur = await db.execute(
        "SELECT * FROM images WHERE book_id=? AND para_hash=? AND mode=? ORDER BY created_at DESC LIMIT 1",
        (book_id, para_hash, mode),
    )
    row = await cur.fetchone()
    return dict(row) if row else None



# ─── Chapter Visuals (cached auto-generated images) ─────────────────────────

async def save_chapter_visuals(db: aiosqlite.Connection, book_id: int,
                                chapter_num: int, visuals: list) -> None:
    """Cache auto-generated visual results for a chapter."""
    await db.execute(
        """INSERT OR REPLACE INTO chapter_visuals (book_id, chapter_num, visuals_json)
           VALUES (?, ?, ?)""",
        (book_id, chapter_num, json.dumps(visuals)),
    )
    await db.commit()


async def list_chapter_images(db: aiosqlite.Connection, book_id: int,
                               chapter_num: int) -> list:
    """Return cached auto-generated visuals for a chapter."""
    cur = await db.execute(
        "SELECT visuals_json FROM chapter_visuals WHERE book_id=? AND chapter_num=?",
        (book_id, chapter_num),
    )
    row = await cur.fetchone()
    if row:
        return json.loads(row["visuals_json"])
    return []


# ─── Gallery (Wiki) ─────────────────────────────────────────────────────────

async def upsert_gallery_entity(db: aiosqlite.Connection, book_id: int, entity_name: str,
                                 entity_type: str, image_path: str,
                                 para_hash: Optional[str] = None, bio: Optional[str] = None) -> int:
    cur = await db.execute(
        "SELECT id, appearances_json, bio FROM gallery WHERE book_id=? AND entity_name=?",
        (book_id, entity_name),
    )
    row = await cur.fetchone()
    if row:
        appearances = json.loads(row["appearances_json"]) if row["appearances_json"] else []
        if para_hash and para_hash not in appearances:
            appearances.append(para_hash)
        final_bio = bio or row["bio"]
        await db.execute(
            "UPDATE gallery SET appearances_json=?, image_path=?, bio=? WHERE id=?",
            (json.dumps(appearances), image_path, final_bio, row["id"]),
        )
        await db.commit()
        return row["id"]
    else:
        apps = [para_hash] if para_hash else []
        cur2 = await db.execute(
            "INSERT INTO gallery (book_id, entity_name, entity_type, image_path, appearances_json, bio) VALUES (?,?,?,?,?,?)",
            (book_id, entity_name, entity_type, image_path, json.dumps(apps), bio),
        )
        await db.commit()
        return cur2.lastrowid


async def list_gallery_entities(db: aiosqlite.Connection, book_id: int) -> List[dict]:
    cur = await db.execute(
        "SELECT * FROM gallery WHERE book_id=? ORDER BY id DESC",
        (book_id,),
    )
    rows = await cur.fetchall()
    res = []
    for r in rows:
        d = dict(r)
        d["image_url"] = d.get("image_path") or d.get("image_url") or ""
        d["created_at"] = d.get("created_at") or ""
        res.append(d)
    return res


async def delete_gallery_entity(db: aiosqlite.Connection, entity_id: int) -> bool:
    cur = await db.execute("SELECT image_path FROM gallery WHERE id=?", (entity_id,))
    row = await cur.fetchone()
    if row and row["image_path"]:
        img_path = row["image_path"]
        # If it's a local filesystem path, remove the file
        if os.path.exists(img_path):
            try:
                os.remove(img_path)
            except OSError:
                pass

    del_cur = await db.execute("DELETE FROM gallery WHERE id=?", (entity_id,))
    await db.commit()
    return del_cur.rowcount > 0



# ─── Chat History ─────────────────────────────────────────────────────────────

async def insert_chat_message(db: aiosqlite.Connection, book_id: int, session_id: str,
                               role: str, content: str,
                               tool_calls: Optional[list] = None) -> int:
    cur = await db.execute(
        "INSERT INTO chat_history (book_id, session_id, role, content, tool_calls_json) VALUES (?,?,?,?,?)",
        (book_id, session_id, role, content,
         json.dumps(tool_calls) if tool_calls else None),
    )
    await db.commit()
    return cur.lastrowid


async def get_chat_history(db: aiosqlite.Connection, book_id: int,
                            session_id: str, limit: int = 20) -> List[dict]:
    cur = await db.execute(
        "SELECT * FROM chat_history WHERE book_id=? AND session_id=? ORDER BY created_at DESC LIMIT ?",
        (book_id, session_id, limit),
    )
    rows = await cur.fetchall()
    return list(reversed([dict(r) for r in rows]))


async def delete_chat_history(db: aiosqlite.Connection, book_id: int, session_id: str) -> bool:
    """Delete all messages for a specific chat session."""
    cur = await db.execute(
        "DELETE FROM chat_history WHERE book_id=? AND session_id=?",
        (book_id, session_id),
    )
    await db.commit()
    return cur.rowcount > 0



# ─── Quiz Results ─────────────────────────────────────────────────────────────

async def insert_quiz_result(db: aiosqlite.Connection, book_id: int, chapter_id: int,
                              score: int, total: int, answers: list) -> int:
    cur = await db.execute(
        "INSERT INTO quiz_results (book_id, chapter_id, score, total, answers_json) VALUES (?,?,?,?,?)",
        (book_id, chapter_id, score, total, json.dumps(answers)),
    )
    await db.commit()
    return cur.lastrowid


async def list_quiz_results(db: aiosqlite.Connection, book_id: int, chapter_id: Optional[int] = None) -> List[dict]:
    """Return historical quiz attempts and scores for a chapter or whole book."""
    if chapter_id is not None:
        cur = await db.execute(
            """SELECT * FROM quiz_results 
               WHERE book_id=? AND chapter_id=? 
               ORDER BY taken_at DESC""",
            (book_id, chapter_id),
        )
    else:
        cur = await db.execute(
            "SELECT * FROM quiz_results WHERE book_id=? ORDER BY taken_at DESC",
            (book_id,),
        )
    rows = await cur.fetchall()
    results = []
    for r in rows:
        d = dict(r)
        try:
            d["answers"] = json.loads(d.get("answers_json", "[]"))
        except Exception:
            d["answers"] = []
        results.append(d)
    return results
