"""
PageMind — Vector Embeddings & RAG Semantic Search Pipeline.

This module handles:
  1. **Dimension Normalization**: Vector scaling & zero-padding to 1536 dimensions
     (aligning with `sqlite-vec` virtual table schema).
  2. **Paced Background Indexing**: Asynchronously computing embeddings for unindexed paragraphs
     in batches of 8 with backoff throttles to respect API rate limits (HTTP 429).
  3. **Hybrid Search**: Fast KNN vector similarity search (`docs_vec MATCH ? AND k = ?`) with
     an automated multi-keyword fallback if vector indexes are missing or unpopulated.
"""
from __future__ import annotations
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
    Normalize vector length and align dimensions to the target size required by `docs_vec`.

    Steps:
      1. Applies L2-norm scaling: each element divided by sqrt(sum(x^2)) so euclidean distance
         accurately models cosine similarity.
      2. Zero-pads if vector dimension is smaller than `target_dim` (e.g. 768 -> 1536).
      3. Truncates if vector dimension exceeds `target_dim` (e.g. 3072 -> 1536).
    """
    if not vec:
        return [0.0] * target_dim

    # Step 1: Compute L2 Euclidean norm
    norm = sum(x * x for x in vec) ** 0.5
    if norm > 0:
        scaled = [x / norm for x in vec]
    else:
        scaled = list(vec)

    # Step 2: Dimension alignment
    if len(scaled) == target_dim:
        return scaled
    elif len(scaled) < target_dim:
        return scaled + [0.0] * (target_dim - len(scaled))
    else:
        return scaled[:target_dim]


async def index_book_paragraphs(db: aiosqlite.Connection, book_id: int, batch_size: int = 8) -> int:
    """
    Generate embeddings for all unindexed paragraphs of a book in paced concurrent batches,
    normalizing vector dimensions and storing them in the `docs_vec` virtual table.

    Args:
        db: Active SQLite connection.
        book_id: Primary key of the book.
        batch_size: Number of paragraphs embedded concurrently per iteration (default 8).

    Returns:
        int: Total count of newly indexed paragraphs.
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

    # Process in paced batches of 8 to avoid rate limits (HTTP 429)
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        
        async def _embed_one(row):
            para_hash = row["para_hash"]
            text = row["text"][:1000]
            for attempt in range(2):
                try:
                    raw_vec = await provider.generate_embedding(text)
                    norm_vec = _normalize_embedding_dim(raw_vec, target_dim=1536)
                    return (para_hash, norm_vec)
                except Exception as e:
                    if attempt == 0:
                        await asyncio.sleep(1.0)  # Brief backoff on rate limit
                    else:
                        log.warning("Failed to embed paragraph %s: %s", para_hash, e)
            return None

        # Execute batch concurrently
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
        # Brief throttle between batches
        if i + batch_size < len(rows):
            await asyncio.sleep(0.2)

    log.info("Indexed %d paragraphs for book %d in docs_vec", indexed_count, book_id)
    return indexed_count


async def auto_index_book_background(book_id: int):
    """
    Background worker task triggered immediately after book upload to generate
    vector embeddings without blocking the client HTTP response.
    """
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
    Perform semantic vector similarity search across indexed book paragraphs using `sqlite-vec`.

    If vector search fails or yields no matches, automatically falls back to multi-keyword
    substring searching across the book's paragraph table.

    Returns:
        List of dicts: `[{'para_hash': '...', 'text': '...', 'distance': 0.12}]`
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
        # sqlite-vec KNN search (requires MATCH ? AND k = ? constraints)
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

        raise ValueError("No vector results found")

    except Exception as e:
        log.warning("Vector similarity search fallback to keyword text search: %s", e)
        # Fallback: multi-keyword LIKE search using up to 5 significant words
        words = [w.strip(".,!?\"'") for w in query.split() if len(w) > 3][:5]
        if not words:
            words = [query[:20]]
        like_clause = " OR ".join(["text LIKE ?" for _ in words])
        params = tuple([book_id] + [f"%{w}%" for w in words] + [limit])
        cur = await db.execute(
            f"SELECT para_hash, text FROM paragraphs WHERE book_id = ? AND ({like_clause}) LIMIT ?",
            params,
        )
        rows = await cur.fetchall()
        return [{"para_hash": r["para_hash"], "text": r["text"], "distance": 0.5} for r in rows]


async def read_passages(db, book_id, chapter, boundary, question):
    """Rank locally within read chapters and the last fully visible paragraph."""
    import os
    import re

    cutoff = -1
    if isinstance(boundary, str) and boundary:
        row = await (await db.execute(
            """SELECT min(p.para_index) FROM paragraphs p JOIN chapters c ON c.id=p.chapter_id
               WHERE p.book_id=? AND c.number=? AND p.para_hash=?""",
            (book_id, chapter, boundary))).fetchone()
        if row[0] is not None:
            cutoff = row[0]
    terms = list(dict.fromkeys(re.findall(r"\w{4,}", question.lower())))[:8]
    vectors = []
    if os.getenv("PAGEMIND_AUTO_INDEX") == "1" and os.getenv("PAGEMIND_TEXT_PROVIDER") != "sarvam":
        vectors = await search_vector_chunks(db, book_id, question, limit=12)
    hashes = [v["para_hash"] for v in vectors]
    scores = ["(instr(lower(p.text), ?) > 0)" for _ in terms]
    scores.extend("3 * (p.para_hash = ?)" for _ in hashes)
    score = " + ".join(scores) or "0.0"
    # On a PDF page only earlier pages have been read with confidence.
    if type(boundary) is int:
        scope = "c.number<=? AND p.source_page<?"
        bounds = (chapter, boundary)
    else:
        scope = "(c.number<? OR (c.number=? AND p.para_index<=?))"
        bounds = (chapter, chapter, cutoff)
    rows = await db.execute(f"""
        SELECT c.number AS chapter, p.source_page AS page, p.para_hash,
               substr(p.text,1,850) AS text, {score} AS relevance
        FROM paragraphs p JOIN chapters c ON c.id=p.chapter_id
        WHERE p.book_id=? AND c.book_id=? AND {scope}
        ORDER BY relevance DESC, c.number DESC, p.para_index DESC LIMIT 5
    """, (*terms, *hashes, book_id, book_id, *bounds))
    return [dict(row) for row in await rows.fetchall()]
