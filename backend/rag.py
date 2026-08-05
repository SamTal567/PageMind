"""
PageMind — Lightweight Local RAG & Vector Search Engine (sqlite-vec + OpenAI text-embedding-3-small).
"""
from __future__ import annotations
import json
import logging
from typing import List, Optional
import aiosqlite

from ai_provider.registry import get_provider

log = logging.getLogger(__name__)


async def index_book_paragraphs(db: aiosqlite.Connection, book_id: int) -> int:
    """
    Generate embeddings for all unindexed paragraphs of a book and store in docs_vec virtual table.
    """
    # Fetch paragraphs that are not yet in docs_vec
    cur = await db.execute(
        """SELECT p.para_hash, p.text 
           FROM paragraphs p 
           LEFT JOIN docs_vec v ON p.para_hash = v.para_hash 
           WHERE p.book_id = ? AND v.para_hash IS NULL AND LENGTH(TRIM(p.text)) > 20""",
        (book_id,)
    )
    rows = await cur.fetchall()
    if not rows:
        return 0

    provider = get_provider()
    indexed_count = 0

    for r in rows:
        para_hash = r["para_hash"]
        text = r["text"][:1000] # clamp chunk length for embedding
        try:
            vec = await provider.generate_embedding(text)
            vec_json = json.dumps(vec)
            await db.execute(
                "INSERT INTO docs_vec (para_hash, book_id, embedding) VALUES (?, ?, ?)",
                (para_hash, book_id, vec_json),
            )
            indexed_count += 1
        except Exception as e:
            log.warning("Failed to embed paragraph %s: %s", para_hash, e)

    await db.commit()
    log.info("Indexed %d paragraphs for book %d in docs_vec", indexed_count, book_id)
    return indexed_count


async def search_vector_chunks(db: aiosqlite.Connection, book_id: int, query: str, limit: int = 5) -> List[dict]:
    """
    Perform semantic vector similarity search across indexed book paragraphs using sqlite-vec.
    Returns list of dicts with keys: para_hash, text, distance.
    """
    if not query.strip():
        return []

    provider = get_provider()
    try:
        query_vec = await provider.generate_embedding(query)
        query_vec_json = json.dumps(query_vec)
    except Exception as e:
        log.error("Failed to generate query embedding: %s", e)
        return []

    try:
        # sqlite-vec KNN search (requires k = ? constraint)
        cur = await db.execute(
            """SELECT v.para_hash, v.distance, p.text
               FROM docs_vec v
               JOIN paragraphs p ON v.para_hash = p.para_hash
               WHERE v.embedding MATCH ? AND v.k = ? AND v.book_id = ?
               ORDER BY v.distance""",
            (query_vec_json, limit, book_id),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    except Exception as e:
        log.warning("Vector similarity search failed (fallback to text search): %s", e)
        # Fallback keyword match if vector extension fails or is unindexed
        cur = await db.execute(
            "SELECT para_hash, text FROM paragraphs WHERE book_id = ? AND text LIKE ? LIMIT ?",
            (book_id, f"%{query[:30]}%", limit),
        )
        rows = await cur.fetchall()
        return [{"para_hash": r["para_hash"], "text": r["text"], "distance": 0.5} for r in rows]
