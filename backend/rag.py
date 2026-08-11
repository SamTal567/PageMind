import asyncio
import json
import logging
from typing import List, Optional
import aiosqlite

from ai_provider.registry import get_provider
import db as database

log = logging.getLogger(__name__)


def _normalize_embedding_dim(vec: List[float], target_dim: int = 1536) -> List[float]:
    """
    Ensure vector matches required target dimension (1536 for sqlite-vec docs_vec schema).
    Zero-pads shorter vectors (e.g. 768-dim Gemini embeddings) or truncates longer ones.
    """
    if len(vec) == target_dim:
        return vec
    elif len(vec) < target_dim:
        return vec + [0.0] * (target_dim - len(vec))
    else:
        return vec[:target_dim]


async def index_book_paragraphs(db: aiosqlite.Connection, book_id: int, batch_size: int = 15) -> int:
    """
    Generate embeddings for all unindexed paragraphs of a book in concurrent batches,
    normalizing vector dimensions and storing in docs_vec virtual table.
    """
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

    # Process in concurrent batches to avoid sequential HTTP bottleneck
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        
        async def _embed_one(row):
            para_hash = row["para_hash"]
            text = row["text"][:1000]
            try:
                raw_vec = await provider.generate_embedding(text)
                norm_vec = _normalize_embedding_dim(raw_vec, target_dim=1536)
                return (para_hash, norm_vec)
            except Exception as e:
                log.warning("Failed to embed paragraph %s: %s", para_hash, e)
                return None

        results = await asyncio.gather(*[_embed_one(r) for r in batch])

        for res in results:
            if res:
                para_hash, norm_vec = res
                vec_json = json.dumps(norm_vec)
                try:
                    await db.execute(
                        "INSERT INTO docs_vec (para_hash, book_id, embedding) VALUES (?, ?, ?)",
                        (para_hash, book_id, vec_json),
                    )
                    indexed_count += 1
                except Exception as e:
                    log.warning("Failed to insert docs_vec for %s: %s", para_hash, e)

        await db.commit()

    log.info("Indexed %d paragraphs for book %d in docs_vec", indexed_count, book_id)
    return indexed_count


async def auto_index_book_background(book_id: int):
    """Background task to auto-index a newly uploaded book without blocking client."""
    try:
        db = await database.get_db()
        try:
            await index_book_paragraphs(db, book_id)
        finally:
            await db.close()
    except Exception as e:
        log.error("Background auto-indexing failed for book %d: %s", book_id, e)


async def search_vector_chunks(db: aiosqlite.Connection, book_id: int, query: str, limit: int = 5) -> List[dict]:
    """
    Perform semantic vector similarity search across indexed book paragraphs using sqlite-vec.
    Returns list of dicts with keys: para_hash, text, distance.
    """
    if not query.strip():
        return []

    provider = get_provider()
    try:
        raw_query_vec = await provider.generate_embedding(query)
        norm_query_vec = _normalize_embedding_dim(raw_query_vec, target_dim=1536)
        query_vec_json = json.dumps(norm_query_vec)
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
        if rows:
            return [dict(r) for r in rows]

        # If no vector matches found (e.g. unindexed), trigger keyword search fallback
        raise ValueError("No vector results found")

    except Exception as e:
        log.warning("Vector similarity search fallback to keyword text search: %s", e)
        # Fallback keyword match if vector extension is unindexed or yields zero
        words = [w for w in query.split() if len(w) > 3]
        kw = words[0] if words else query[:20]
        cur = await db.execute(
            "SELECT para_hash, text FROM paragraphs WHERE book_id = ? AND text LIKE ? LIMIT ?",
            (book_id, f"%{kw}%", limit),
        )
        rows = await cur.fetchall()
        return [{"para_hash": r["para_hash"], "text": r["text"], "distance": 0.5} for r in rows]

