import pytest
from fastapi.testclient import TestClient
import sys
import os
import asyncio
import sqlite3
from pathlib import Path
from unittest.mock import ANY, AsyncMock, Mock
import fitz
from pydantic import TypeAdapter, ValidationError

# Ensure backend root is in sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import db as database
import main
import models
from main import app
from rag import _normalize_embedding_dim
from services.image_service import _extract_character_entity_name


@pytest.fixture(scope="session", autouse=True)
def init_test_database(tmp_path_factory):
    """Create an isolated, minimally seeded database for API tests."""
    original_db_path = database.DB_PATH
    database.DB_PATH = str(tmp_path_factory.mktemp("database") / "pagemind.db")
    asyncio.run(database.init_db())

    async def seed_database():
        db = await database.get_db()
        book_id = await database.insert_book(db, "Test Book", None, "test.pdf")
        await database.insert_chapters(
            db,
            book_id,
            [{"number": 1, "title": "Chapter 1", "start_page": 1, "text_content": "Test text."}],
        )
        await db.close()

    asyncio.run(seed_database())
    yield
    database.DB_PATH = original_db_path


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client):
    """Verify backend health endpoint returns 200 OK."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "pagemind-api"


def test_upload_path_never_uses_client_filename(monkeypatch, tmp_path):
    """A malicious upload name must not be able to escape the books directory."""
    books_dir = tmp_path / "books"
    monkeypatch.setattr(main, "BOOKS_DIR", str(books_dir))

    upload_path = main.build_upload_book_path("../../outside.pdf")

    assert upload_path.parent == books_dir.resolve()
    assert upload_path.suffix == ".pdf"
    assert upload_path.name != "outside.pdf"


def test_init_db_twice_migrates_legacy_paragraphs_and_preserves_semantics(tmp_path):
    """Missing semantic columns must be added without losing legacy rows or repeatability."""
    legacy_path = tmp_path / "legacy.db"
    with sqlite3.connect(legacy_path) as db:
        db.execute(
            """CREATE TABLE paragraphs (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   book_id INTEGER NOT NULL,
                   chapter_id INTEGER NOT NULL,
                   para_index INTEGER NOT NULL,
                   para_hash TEXT NOT NULL,
                   text TEXT NOT NULL
               )"""
        )
        db.execute(
            "INSERT INTO paragraphs (book_id, chapter_id, para_index, para_hash, text) VALUES (1,1,0,'legacy-existing','Existing')"
        )

    original_db_path = database.DB_PATH
    database.DB_PATH = str(legacy_path)
    try:
        asyncio.run(database.init_db())
        asyncio.run(database.init_db())

        async def scenario():
            db = await database.get_db()
            try:
                columns = await (await db.execute("PRAGMA table_info(paragraphs)")).fetchall()
                expected = {"block_type", "block_level", "list_kind", "list_marker", "label", "source_page"}
                assert expected <= {row["name"] for row in columns}

                book_id = await database.insert_book(db, "Migrated", None, "migrated.pdf")
                await database.insert_chapters(
                    db,
                    book_id,
                    [{"number": 1, "title": "One", "start_page": 1, "text_content": "Legacy\n\nTerm"}],
                )
                chapter_id = (await database.list_chapters(db, book_id))[0]["id"]
                await database.insert_paragraphs(
                    db,
                    book_id,
                    chapter_id,
                    [
                        {"index": 1, "para_hash": "legacy-new", "text": "Legacy"},
                        {
                            "index": 2,
                            "para_hash": "semantic",
                            "text": "Meaning",
                            "type": "definition",
                            "level": 3,
                            "list_kind": "ordered",
                            "marker": "1.",
                            "label": "Term",
                            "page": 9,
                        },
                    ],
                )
                rows = await (await db.execute("SELECT * FROM paragraphs ORDER BY id")).fetchall()
                return [dict(row) for row in rows]
            finally:
                await db.close()

        rows = asyncio.run(scenario())
    finally:
        database.DB_PATH = original_db_path

    assert rows[0]["block_type"] == "paragraph"
    assert all(rows[0][key] is None for key in ("block_level", "list_kind", "list_marker", "label", "source_page"))
    assert rows[1]["block_type"] == "paragraph"
    assert all(rows[1][key] is None for key in ("block_level", "list_kind", "list_marker", "label", "source_page"))
    assert {
        key: rows[2][key]
        for key in ("block_type", "block_level", "list_kind", "list_marker", "label", "source_page")
    } == {
        "block_type": "definition",
        "block_level": 3,
        "list_kind": "ordered",
        "list_marker": "1.",
        "label": "Term",
        "source_page": 9,
    }


def test_list_books_endpoint(client):
    """Verify listing books returns 200 OK and a list."""
    response = client.get("/books")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_single_book_endpoint(client):
    """Verify fetching single book returns 200 or 404 cleanly."""
    response = client.get("/books/1")
    assert response.status_code == 200


@pytest.fixture(autouse=True)
def disable_paid_indexing(monkeypatch):
    monkeypatch.setenv("PAGEMIND_AUTO_INDEX", "0")


@pytest.fixture
def fake_provider(monkeypatch):
    provider = Mock(chat=AsyncMock(return_value="No evidence"),
                    generate_json=AsyncMock(return_value={"phrases": [], "questions": []}))
    monkeypatch.setattr(main, "get_provider", lambda: provider)
    return provider


def test_slang_scan_endpoint(client, fake_provider):
    response = client.post("/slang/scan", json={"book_id": 1, "chapter_id": 1})
    assert response.status_code == 200
    if response.status_code == 200:
        assert "phrases" in response.json()


def test_quiz_generate_endpoint(client, fake_provider):
    response = client.post("/quiz/generate", json={"book_id": 1, "chapter_id": 1})
    assert response.status_code == 200
    if response.status_code == 200:
        assert "questions" in response.json()


def test_quiz_submit_endpoint(client):
    """Verify quiz submit endpoint saves quiz score."""
    payload = {
        "book_id": 1,
        "chapter_id": 1,
        "score": 10,
        "total": 10,
        "answers": [{"question": "Q1", "correct": True}]
    }
    response = client.post("/quiz/submit", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["score"] == 10


def test_chat_endpoint(client, fake_provider):
    payload = {
        "book_id": 1,
        "session_id": "unit_test_session_999",
        "message": "Hello reading companion!",
        "chapter_num": 1
    }
    response = client.post("/chat", json=payload)
    assert response.status_code == 200
    if response.status_code == 200:
        assert "content" in response.json()


def test_vector_dimension_normalizer():
    """Verify vector dimension normalization zero-pads or truncates to 1536 with unit L2 norm."""
    short_vec = [0.1] * 768
    norm_short = _normalize_embedding_dim(short_vec, target_dim=1536)
    assert len(norm_short) == 1536
    assert norm_short[0] > 0
    assert norm_short[768] == 0.0
    # Vector length should have unit norm
    assert round(sum(x * x for x in norm_short), 2) == 1.0

    long_vec = [0.5] * 2000
    norm_long = _normalize_embedding_dim(long_vec, target_dim=1536)
    assert len(norm_long) == 1536

    exact_vec = [0.2] * 1536
    norm_exact = _normalize_embedding_dim(exact_vec, target_dim=1536)
    assert len(norm_exact) == 1536


def test_character_entity_name_extractor():
    """Verify character entity extraction filters stopwords cleanly."""
    text1 = "Suddenly Elizabeth Bennet walked into the grand ballroom with Darcy."
    name1 = _extract_character_entity_name(text1)
    assert name1 in ("Elizabeth Bennet", "Darcy", "Elizabeth")

    text2 = "The mystery man stood in silence."
    name2 = _extract_character_entity_name(text2)
    assert name2 != "The"


def test_gallery_endpoints(client):
    """Verify listing gallery entities, adding card, and deleting card."""
    add_resp = client.post("/gallery/add", json={
        "book_id": 1,
        "entity_name": "Test Hero",
        "entity_type": "character",
        "image_url": "/images/test.jpg",
        "bio": "Test hero bio summary."
    })
    assert add_resp.status_code == 200
    ent_id = add_resp.json()["id"]

    list_resp = client.get("/books/1/gallery")
    assert list_resp.status_code == 200
    assert any(item["id"] == ent_id for item in list_resp.json())

    del_resp = client.delete(f"/gallery/{ent_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["ok"] is True


def test_annotations_endpoints(client):
    """Verify creating, listing with rich fields, and deleting annotations."""
    # 1. Create annotation with note and emoji reactions
    create_resp = client.post("/books/1/annotations", json={
        "book_id": 1,
        "para_hash": "test_para_hash_123",
        "chapter_id": 1,
        "note_text": "An intriguing reflection on human nature #insight",
        "emojis": ["💡", "🔥"]
    })
    assert create_resp.status_code == 200
    ann_id = create_resp.json()["id"]
    assert ann_id > 0

    # 2. List annotations
    list_resp = client.get("/books/1/annotations")
    assert list_resp.status_code == 200
    anns = list_resp.json()
    assert isinstance(anns, list)
    target = next((a for a in anns if a["para_hash"] == "test_para_hash_123"), None)
    assert target is not None
    assert target["note_text"] == "An intriguing reflection on human nature #insight"
    assert "💡" in target["emojis"]
    assert "🔥" in target["emojis"]

    # 3. Delete annotation by ID
    del_resp = client.delete(f"/books/1/annotations/{ann_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["ok"] is True

    # 4. Verify gone from listing
    list_after = client.get("/books/1/annotations")
    assert not any(a["id"] == ann_id for a in list_after.json())


@pytest.fixture
def seeded_media_book(media_storage):
    """A chapter with two paragraphs and a table anchored after paragraph zero."""
    async def seed():
        db = await database.get_db()
        try:
            book_id = await database.insert_book(db, "Media API Book", None, "media-api.pdf")
            await database.insert_chapters(
                db,
                book_id,
                [{"number": 1, "title": "Chapter 1", "start_page": 1, "text_content": "First\n\nSecond"}],
            )
            chapter_id = (await database.list_chapters(db, book_id))[0]["id"]
            old_media_file = write_png(Path(main.PDF_MEDIA_DIR) / str(book_id) / "old-media.png")
            await database.insert_paragraphs(
                db,
                book_id,
                chapter_id,
                [
                    {"index": 0, "para_hash": main.pdf_parser.compute_para_hash("First"), "text": "First"},
                    {"index": 1, "para_hash": main.pdf_parser.compute_para_hash("Second"), "text": "Second"},
                ],
            )
            await database.insert_chapter_media(
                db,
                book_id,
                chapter_id,
                [sample_media(media_type="table", after_para_index=0, file_path=str(old_media_file))],
            )
            return book_id
        finally:
            await db.close()

    return asyncio.run(seed())


@pytest.fixture
def seeded_text_book():
    """A legacy text-only chapter with no stored media rows."""
    async def seed():
        db = await database.get_db()
        try:
            book_id = await database.insert_book(db, "Text API Book", None, "text-api.pdf")
            await database.insert_chapters(
                db,
                book_id,
                [{"number": 1, "title": "Chapter 1", "start_page": 1, "text_content": "Only text"}],
            )
            chapter_id = (await database.list_chapters(db, book_id))[0]["id"]
            await database.insert_paragraphs(
                db,
                book_id,
                chapter_id,
                [{"index": 0, "para_hash": "text-only-hash", "text": "Only text"}],
            )
            return book_id
        finally:
            await db.close()

    return asyncio.run(seed())


@pytest.fixture
def seeded_structured_book(media_storage):
    """Semantic text rows with media between adjacent list items and a media-free list chapter."""
    async def seed():
        db = await database.get_db()
        try:
            book_id = await database.insert_book(db, "Structured API Book", None, "structured.pdf")
            await database.insert_chapters(
                db,
                book_id,
                [
                    {"number": 1, "title": "Mixed", "start_page": 38, "text_content": "Mixed"},
                    {"number": 2, "title": "Grouped", "start_page": 45, "text_content": "Grouped"},
                ],
            )
            chapters = await database.list_chapters(db, book_id)
            rows = [
                {"index": 0, "para_hash": "heading-hash", "text": "Architecture", "type": "heading", "level": 2, "page": 38},
                {"index": 1, "para_hash": "list-a", "text": "First", "type": "list_item", "level": 0, "list_kind": "unordered", "marker": "\u2022", "page": 39},
                {"index": 2, "para_hash": "list-b", "text": "Nested", "type": "list_item", "level": 1, "list_kind": "unordered", "marker": "\u25e6", "page": 39},
                {"index": 3, "para_hash": "definition-hash", "text": "Meaning", "type": "definition", "label": "Term", "page": 40},
                {"index": 4, "para_hash": "paragraph-hash", "text": "Body", "type": "paragraph", "page": 41},
                {"index": 5, "para_hash": "quote-hash", "text": "Quoted", "type": "quote", "page": 42},
                {"index": 6, "para_hash": "code-hash", "text": "print('x')", "type": "code", "page": 43},
                {"index": 7, "para_hash": "scene-hash", "text": "* * *", "type": "scene_break", "page": 44},
            ]
            await database.insert_paragraphs(db, book_id, chapters[0]["id"], rows)
            media_file = write_png(Path(main.PDF_MEDIA_DIR) / str(book_id) / "split.png")
            await database.insert_chapter_media(
                db,
                book_id,
                chapters[0]["id"],
                [sample_media(source_page=39, after_para_index=1, file_path=str(media_file))],
            )
            await database.insert_paragraphs(db, book_id, chapters[1]["id"], rows[1:3])
            return book_id
        finally:
            await db.close()

    return asyncio.run(seed())


def test_chapter_endpoint_returns_backward_compatible_mixed_blocks(client, seeded_media_book):
    """Removing ordered content blocks must break mixed text-and-media chapter responses."""
    book_id = seeded_media_book
    response = client.get(f"/books/{book_id}/chapters/1/text")
    assert response.status_code == 200
    body = response.json()
    assert "text_content" in body
    assert "paragraphs" in body
    assert [block["type"] for block in body["content_blocks"]] == [
        "paragraph", "table", "paragraph"
    ]


def test_old_chapter_without_media_synthesizes_paragraph_blocks(client, seeded_text_book):
    """A text-only chapter must still expose paragraph content blocks after media support is added."""
    response = client.get(f"/books/{seeded_text_book}/chapters/1/text")
    body = response.json()
    assert response.status_code == 200
    assert all(block["type"] == "paragraph" for block in body["content_blocks"])
    assert body["paragraphs"] == [{
        "index": 0,
        "para_hash": "text-only-hash",
        "text": "Only text",
        "type": "paragraph",
        "level": None,
        "kind": None,
        "marker": None,
        "label": None,
        "source_page": None,
    }]


def test_content_block_models_validate_every_supported_variant():
    adapter = TypeAdapter(models.ContentBlock)
    text = {"index": 0, "para_hash": "hash", "text": "Text", "source_page": 7}
    variants = [
        {"type": "heading", **text, "level": 2},
        {"type": "paragraph", **text},
        {
            "type": "list",
            "items": [{**text, "kind": "ordered", "marker": "1.", "level": 0}],
        },
        {"type": "definition", **text, "label": "Term"},
        {"type": "quote", **text},
        {"type": "code", **text},
        {"type": "scene_break", **text},
        {"type": "image", "id": 1, "source_page": 1, "url": "/image", "width": 10, "height": 20},
        {"type": "table", "id": 2, "source_page": 2, "url": "/table", "width": 30, "height": 40},
    ]

    assert [adapter.validate_python(block).type for block in variants] == [
        "heading", "paragraph", "list", "definition", "quote", "code", "scene_break", "image", "table"
    ]


@pytest.mark.parametrize(
    "block",
    [
        {"type": "unknown", "index": 0, "para_hash": "hash", "text": "Text", "source_page": 1},
        {
            "type": "list",
            "items": [{
                "index": 0, "para_hash": "hash", "text": "Text", "kind": "bullet",
                "marker": "-", "level": 0, "source_page": 1,
            }],
        },
        {"type": "heading", "index": 0, "para_hash": "hash", "text": "Text", "level": 1, "source_page": 1},
        {"type": "paragraph", "index": 0, "para_hash": "hash", "text": "Text", "source_page": 0},
    ],
)
def test_content_block_models_reject_invalid_discriminants_and_metadata(block):
    with pytest.raises(ValidationError):
        TypeAdapter(models.ContentBlock).validate_python(block)


def test_chapter_endpoint_maps_semantics_and_splits_lists_at_media(client, seeded_structured_book):
    response = client.get(f"/books/{seeded_structured_book}/chapters/1/text")
    assert response.status_code == 200
    body = response.json()
    blocks = body["content_blocks"]

    assert [block["type"] for block in blocks] == [
        "heading", "list", "image", "list", "definition", "paragraph", "quote", "code", "scene_break"
    ]
    assert [item["para_hash"] for item in blocks[1]["items"]] == ["list-a"]
    assert [item["para_hash"] for item in blocks[3]["items"]] == ["list-b"]
    assert [
        (item["kind"], item["marker"], item["level"], item["source_page"])
        for block in (blocks[1], blocks[3])
        for item in block["items"]
    ] == [("unordered", "\u2022", 0, 39), ("unordered", "\u25e6", 1, 39)]
    assert [
        (block["type"], block.get("para_hash"), block["source_page"])
        for block in blocks
        if block["type"] != "list"
    ] == [
        ("heading", "heading-hash", 38),
        ("image", None, 39),
        ("definition", "definition-hash", 40),
        ("paragraph", "paragraph-hash", 41),
        ("quote", "quote-hash", 42),
        ("code", "code-hash", 43),
        ("scene_break", "scene-hash", 44),
    ]
    assert blocks[4]["label"] == "Term"
    forbidden = {"page", "block_type", "block_level", "list_kind", "list_marker"}
    for block in blocks:
        assert forbidden.isdisjoint(block)
        for item in block.get("items", []):
            assert forbidden.isdisjoint(item)

    assert body["paragraphs"][0] == {
        "index": 0,
        "para_hash": "heading-hash",
        "text": "Architecture",
        "type": "heading",
        "level": 2,
        "kind": None,
        "marker": None,
        "label": None,
        "source_page": 38,
    }
    assert body["paragraphs"][1]["kind"] == "unordered"
    assert body["paragraphs"][1]["marker"] == "\u2022"


def test_chapter_endpoint_groups_adjacent_lists_without_media(client, seeded_structured_book):
    response = client.get(f"/books/{seeded_structured_book}/chapters/2/text")
    assert response.status_code == 200
    assert [block["type"] for block in response.json()["content_blocks"]] == ["list"]
    assert [item["para_hash"] for item in response.json()["content_blocks"][0]["items"]] == [
        "list-a", "list-b"
    ]


@pytest.fixture
def media_storage(monkeypatch, tmp_path):
    storage_root = tmp_path / "storage"
    (storage_root / "books").mkdir(parents=True)
    monkeypatch.setattr(main, "STORAGE_PATH", str(storage_root))
    monkeypatch.setattr(main, "BOOKS_DIR", str(storage_root / "books"))
    monkeypatch.setattr(main, "PDF_MEDIA_DIR", str(storage_root / "pdf-media"))
    return storage_root


async def persisted_text_counts():
    db = await database.get_db()
    try:
        counts = []
        for table in ("books", "chapters", "paragraphs"):
            row = await (await db.execute(f"SELECT COUNT(*) AS count FROM {table}")).fetchone()
            counts.append(row["count"])
        return tuple(counts)
    finally:
        await db.close()


def test_upload_parser_failure_removes_source_and_schedules_no_rag(monkeypatch, media_storage):
    """A parser exception after saving must leave neither source nor persisted text state."""
    before = asyncio.run(persisted_text_counts())
    index_spy = AsyncMock()

    def fail_parse(_pdf_path, media_output_dir, structured_text=False):
        assert structured_text is True
        raise RuntimeError("parse failed")

    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Broken", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fail_parse)
    monkeypatch.setattr(main.rag, "auto_index_book_background", index_spy)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(
            "/books/upload",
            files={"file": ("broken.pdf", b"broken-pdf", "application/pdf")},
        )

    assert response.status_code == 500
    assert asyncio.run(persisted_text_counts()) == before
    assert list((media_storage / "books").iterdir()) == []
    index_spy.assert_not_awaited()


def test_upload_paragraph_failure_rolls_back_and_removes_source(monkeypatch, media_storage):
    """A text-row failure must roll back book and chapter rows before any indexing is scheduled."""
    before = asyncio.run(persisted_text_counts())
    index_spy = AsyncMock()

    def fake_extract_chapters(_pdf_path, media_output_dir, structured_text=False):
        assert structured_text is True
        return [{
            "number": 1,
            "title": "Chapter 1",
            "start_page": 1,
            "text_content": "Structured text",
            "blocks": [{
                "index": 0,
                "para_hash": "structured-hash",
                "text": "Structured text",
                "type": "paragraph",
                "page": 1,
            }],
        }]

    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Broken", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_extract_chapters)
    monkeypatch.setattr(main.database, "insert_paragraphs", AsyncMock(side_effect=RuntimeError("insert failed")))
    monkeypatch.setattr(main.rag, "auto_index_book_background", index_spy)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(
            "/books/upload",
            files={"file": ("broken.pdf", b"broken-pdf", "application/pdf")},
        )

    assert response.status_code == 500
    assert asyncio.run(persisted_text_counts()) == before
    assert list((media_storage / "books").iterdir()) == []
    index_spy.assert_not_awaited()


def test_upload_finalizes_extracted_media(client, monkeypatch, media_storage):
    """Omitting staged-media finalization must leave uploaded media unavailable to the chapter API."""
    def fake_extract_chapters(_pdf_path, media_output_dir, structured_text=False):
        staged_file = write_png(Path(media_output_dir) / "staged-image.png")
        return [{
            "number": 1,
            "title": "Chapter 1",
            "start_page": 1,
            "text_content": "Uploaded text",
            "media": [{
                **sample_media(source_page=1, temporary_file_path=str(staged_file)),
            }],
        }]

    extract_mock = Mock(side_effect=fake_extract_chapters)
    index_spy = AsyncMock()
    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Uploaded", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", extract_mock)
    monkeypatch.setattr(main.rag, "auto_index_book_background", index_spy)

    response = client.post(
        "/books/upload",
        files={"file": ("book.pdf", b"not-a-real-pdf", "application/pdf")},
    )

    assert response.status_code == 200
    book_id = response.json()["id"]
    extract_mock.assert_called_once_with(ANY, media_output_dir=ANY, structured_text=True)
    index_spy.assert_not_awaited()

    async def media_rows():
        db = await database.get_db()
        try:
            chapter_id = (await database.list_chapters(db, book_id))[0]["id"]
            return await database.list_chapter_media(db, book_id, chapter_id)
        finally:
            await db.close()

    rows = asyncio.run(media_rows())
    assert len(rows) == 1
    assert Path(rows[0]["file_path"]).is_file()
    assert Path(rows[0]["file_path"]).name == f"image-p1-0-{'a' * 8}.png"


def test_upload_persists_shared_page_and_fallback_structured_rows(monkeypatch, media_storage):
    """Upload must persist Task 3 block order, identity, normalization, semantics, and pages unchanged."""
    chapters = [
        {
            "number": 1,
            "title": "Shared page",
            "start_page": 1,
            "text_content": "Shared body",
            "blocks": [{
                "index": 0,
                "para_hash": "shared-hash",
                "text": "Shared body",
                "type": "paragraph",
                "page": 1,
            }],
        },
        {
            "number": 2,
            "title": "Forced fallback",
            "start_page": 2,
            "text_content": "Fallback heading\n\nFallback body",
            "blocks": [
                {
                    "index": 0,
                    "para_hash": "fallback-heading",
                    "text": "Fallback heading",
                    "type": "heading",
                    "level": 3,
                    "page": 2,
                },
                {
                    "index": 1,
                    "para_hash": "fallback-body",
                    "text": "Fallback body",
                    "type": "paragraph",
                    "page": 2,
                },
            ],
        },
    ]
    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Structured", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", Mock(return_value=chapters))
    monkeypatch.setattr(main.rag, "auto_index_book_background", AsyncMock())

    with TestClient(app) as test_client:
        response = test_client.post(
            "/books/upload",
            files={"file": ("structured.pdf", b"structured-pdf", "application/pdf")},
        )

    assert response.status_code == 200
    book_id = response.json()["id"]

    async def persisted_rows():
        db = await database.get_db()
        try:
            result = []
            for chapter in await database.list_chapters(db, book_id):
                rows = await database.list_paragraphs(db, book_id, chapter["id"])
                result.append([
                    {
                        "index": row["para_index"],
                        "para_hash": row["para_hash"],
                        "text": row["text"],
                        "type": row["block_type"],
                        "level": row["block_level"],
                        "list_kind": row["list_kind"],
                        "marker": row["list_marker"],
                        "label": row["label"],
                        "page": row["source_page"],
                    }
                    for row in rows
                ])
            return result
        finally:
            await db.close()

    assert asyncio.run(persisted_rows()) == [
        [{
            "index": 0, "para_hash": "shared-hash", "text": "Shared body",
            "type": "paragraph", "level": None, "list_kind": None,
            "marker": None, "label": None, "page": 1,
        }],
        [
            {
                "index": 0, "para_hash": "fallback-heading", "text": "Fallback heading",
                "type": "heading", "level": 3, "list_kind": None,
                "marker": None, "label": None, "page": 2,
            },
            {
                "index": 1, "para_hash": "fallback-body", "text": "Fallback body",
                "type": "paragraph", "level": None, "list_kind": None,
                "marker": None, "label": None, "page": 2,
            },
        ],
    ]


@pytest.fixture
def text_pdf_bytes():
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Chapter 1\n\nA text-only upload still succeeds.")
    try:
        return document.tobytes()
    finally:
        document.close()


def test_upload_survives_media_extraction_failure(client, monkeypatch, media_storage, text_pdf_bytes):
    """A media extraction failure must not reject an otherwise text-readable upload."""
    def raise_media_error(*_args, **_kwargs):
        raise RuntimeError("media extraction failed")

    monkeypatch.setattr(main.pdf_parser, "extract_page_media", raise_media_error)
    response = client.post(
        "/books/upload",
        files={"file": ("book.pdf", text_pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["chapters_count"] >= 1


def test_upload_finalization_failure_keeps_text_upload(monkeypatch, media_storage):
    """A staged-media move failure must not reject a valid text-only upload."""
    def fake_extract_chapters(_pdf_path, media_output_dir, structured_text=False):
        staged_file = write_png(Path(media_output_dir) / "upload-media.png")
        return [{
            "number": 1,
            "title": "Chapter 1",
            "start_page": 1,
            "text_content": "Upload text survives.",
            "media": [{
                **sample_media(source_page=1, temporary_file_path=str(staged_file)),
            }],
        }]

    def fail_finalization(*_args, **_kwargs):
        raise OSError("staged media is unavailable")

    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Uploaded", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_extract_chapters)
    monkeypatch.setattr(main, "finalize_book_media", fail_finalization)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(
            "/books/upload",
            files={"file": ("book.pdf", b"text-valid.pdf", "application/pdf")},
        )

        assert response.status_code == 200
        chapter_response = test_client.get(f"/books/{response.json()['id']}/chapters/1/text")
        assert chapter_response.status_code == 200
        assert chapter_response.json()["text_content"] == "Upload text survives."


def test_upload_metadata_failure_removes_inserted_media_rows(monkeypatch, media_storage):
    """A later media-row failure must not leave earlier rows pointing at removed files."""
    def fake_extract_chapters(_pdf_path, media_output_dir, structured_text=False):
        first = write_png(Path(media_output_dir) / "upload-one.png")
        second = write_png(Path(media_output_dir) / "upload-two.png")
        return [
            {
                "number": 1,
                "title": "Chapter 1",
                "start_page": 1,
                "text_content": "First uploaded chapter.",
                "media": [{**sample_media(source_page=1, temporary_file_path=str(first))}],
            },
            {
                "number": 2,
                "title": "Chapter 2",
                "start_page": 2,
                "text_content": "Second uploaded chapter.",
                "media": [{**sample_media(source_page=2, temporary_file_path=str(second))}],
            },
        ]

    real_insert = main.database.insert_chapter_media
    calls = 0

    async def fail_second_insert(db, book_id, chapter_id, media, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("metadata insert failed")
        await real_insert(db, book_id, chapter_id, media, **kwargs)

    monkeypatch.setattr(main.pdf_parser, "detect_title_author", lambda _path: {"title": "Uploaded", "author": None})
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_extract_chapters)
    monkeypatch.setattr(main.database, "insert_chapter_media", fail_second_insert)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(
            "/books/upload",
            files={"file": ("book.pdf", b"text-valid.pdf", "application/pdf")},
        )

        assert response.status_code == 200
        book_id = response.json()["id"]
        chapters = test_client.get(f"/books/{book_id}/chapters").json()
        assert all(
            all(
                block["type"] == "paragraph"
                for block in test_client.get(
                    f"/books/{book_id}/chapters/{chapter['number']}/text"
                ).json()["content_blocks"]
            )
            for chapter in chapters
        )
        assert not (Path(main.PDF_MEDIA_DIR) / str(book_id)).exists()

    async def media_rows():
        db = await database.get_db()
        try:
            rows = []
            for chapter in await database.list_chapters(db, book_id):
                rows.extend(await database.list_chapter_media(db, book_id, chapter["id"]))
            return rows
        finally:
            await db.close()

    assert asyncio.run(media_rows()) == []


def test_reparse_replaces_media_records_and_files(client, seeded_media_book, monkeypatch):
    """Reparse must replace stale chapter-media rows and their old on-disk files together."""
    def fake_reparse_chapters_with_one_media(_pdf_path, media_output_dir, *, structured_text):
        staged_file = write_png(Path(media_output_dir) / "reparsed-table.png")
        return [{
            "number": 1,
            "title": "Reparsed Chapter",
            "start_page": 1,
            "text_content": "Reparsed text",
            "media": [{
                **sample_media(media_type="table", source_page=2, temporary_file_path=str(staged_file)),
            }],
        }]

    extract_mock = Mock(side_effect=fake_reparse_chapters_with_one_media)
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", extract_mock)
    response = client.post(f"/admin/reparse/{seeded_media_book}")

    assert response.status_code == 200
    extract_mock.assert_called_once_with("media-api.pdf", media_output_dir=ANY, structured_text=True)

    async def media_rows():
        db = await database.get_db()
        try:
            chapter_id = (await database.list_chapters(db, seeded_media_book))[0]["id"]
            return await database.list_chapter_media(db, seeded_media_book, chapter_id)
        finally:
            await db.close()

    rows = asyncio.run(media_rows())
    assert len(rows) == 1
    media_dir = Path(main.PDF_MEDIA_DIR) / str(seeded_media_book)
    assert [file.name for file in media_dir.iterdir()] == [f"table-p2-0-{'a' * 8}.png"]


def test_reparse_relinks_highlight_and_annotation_to_replacement_chapter(
    client, seeded_media_book, monkeypatch
):
    """Unchanged paragraph anchors must remain visible after chapter rows are replaced."""
    para_hash = main.pdf_parser.compute_para_hash("First")
    highlight = client.post(
        f"/books/{seeded_media_book}/highlights",
        json={
            "book_id": seeded_media_book,
            "chapter_id": 1,
            "para_hash": para_hash,
            "color": "yellow",
            "selected_text": "First",
            "note": "kept highlight",
        },
    )
    annotation = client.post(
        f"/books/{seeded_media_book}/annotations",
        json={
            "book_id": seeded_media_book,
            "chapter_id": 1,
            "para_hash": para_hash,
            "note_text": "kept annotation",
            "emojis": ["note"],
        },
    )
    assert highlight.status_code == 200
    assert annotation.status_code == 200

    def unchanged_reparse(_pdf_path, media_output_dir, *, structured_text):
        staged_file = write_png(Path(media_output_dir) / "replacement.png")
        return [{
            "number": 1,
            "title": "Chapter 1",
            "start_page": 1,
            "text_content": "First\n\nSecond",
            "media": [{
                **sample_media(source_page=1, temporary_file_path=str(staged_file)),
            }],
        }]

    monkeypatch.setattr(main.pdf_parser, "extract_chapters", unchanged_reparse)
    assert client.post(f"/admin/reparse/{seeded_media_book}").status_code == 200

    visible_highlights = client.get(
        f"/books/{seeded_media_book}/highlights", params={"chapter": 1}
    ).json()
    visible_annotations = client.get(f"/books/{seeded_media_book}/annotations").json()
    assert [item["note"] for item in visible_highlights] == ["kept highlight"]
    assert [item["note_text"] for item in visible_annotations] == ["kept annotation"]
    assert visible_highlights[0]["chapter_id"] is not None
    assert visible_annotations[0]["chapter_id"] == visible_highlights[0]["chapter_id"]
    assert visible_annotations[0]["chapter_num"] == 1


def test_reparse_finalization_failure_preserves_current_content(seeded_media_book, monkeypatch):
    """A failed staged-media finalization must leave the existing chapter and media visible."""
    def fake_reparse_chapters(_pdf_path, media_output_dir, *, structured_text):
        staged_file = write_png(Path(media_output_dir) / "replacement-media.png")
        return [{
            "number": 1,
            "title": "Replacement Chapter",
            "start_page": 1,
            "text_content": "Replacement text",
            "media": [{
                **sample_media(source_page=2, temporary_file_path=str(staged_file)),
            }],
        }]

    def fail_finalization(*_args, **_kwargs):
        raise OSError("staged media is unavailable")

    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_reparse_chapters)
    monkeypatch.setattr(main, "finalize_book_media", fail_finalization)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(f"/admin/reparse/{seeded_media_book}")
        assert response.status_code == 500

        chapter_response = test_client.get(f"/books/{seeded_media_book}/chapters/1/text")
        assert chapter_response.status_code == 200
        assert chapter_response.json()["text_content"] == "First\n\nSecond"
        assert [block["type"] for block in chapter_response.json()["content_blocks"]] == [
            "paragraph", "table", "paragraph"
        ]


def test_reparse_metadata_failure_preserves_current_content_and_media(seeded_media_book, monkeypatch):
    """A later metadata insert failure must roll back both new rows and the media swap."""
    def fake_reparse_chapters(_pdf_path, media_output_dir, *, structured_text):
        first = write_png(Path(media_output_dir) / "replacement-one.png")
        second = write_png(Path(media_output_dir) / "replacement-two.png")
        return [
            {
                "number": 1,
                "title": "Replacement 1",
                "start_page": 1,
                "text_content": "Replacement one.",
                "media": [{**sample_media(source_page=1, temporary_file_path=str(first))}],
            },
            {
                "number": 2,
                "title": "Replacement 2",
                "start_page": 2,
                "text_content": "Replacement two.",
                "media": [{**sample_media(source_page=2, temporary_file_path=str(second))}],
            },
        ]

    real_insert = main.database.insert_chapter_media
    calls = 0

    async def fail_second_insert(db, book_id, chapter_id, media, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("metadata insert failed")
        await real_insert(db, book_id, chapter_id, media, **kwargs)

    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_reparse_chapters)
    monkeypatch.setattr(main.database, "insert_chapter_media", fail_second_insert)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post(f"/admin/reparse/{seeded_media_book}")
        assert response.status_code == 500

        chapter_response = test_client.get(f"/books/{seeded_media_book}/chapters/1/text")
        assert chapter_response.status_code == 200
        assert chapter_response.json()["text_content"] == "First\n\nSecond"
        assert [block["type"] for block in chapter_response.json()["content_blocks"]] == [
            "paragraph", "table", "paragraph"
        ]
        assert (Path(main.PDF_MEDIA_DIR) / str(seeded_media_book) / "old-media.png").is_file()

    async def media_rows():
        db = await database.get_db()
        try:
            chapter = (await database.list_chapters(db, seeded_media_book))[0]
            return await database.list_chapter_media(db, seeded_media_book, chapter["id"])
        finally:
            await db.close()

    rows = asyncio.run(media_rows())
    assert len(rows) == 1
    assert Path(rows[0]["file_path"]).name == "old-media.png"


def test_reparse_keeps_existing_content_when_parsing_fails(client, seeded_media_book, monkeypatch):
    """Deleting chapter rows before parsing succeeds would destroy readable existing content."""
    def fail_reparse(*_args, **_kwargs):
        raise RuntimeError("parse failed")

    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fail_reparse)
    with pytest.raises(RuntimeError, match="parse failed"):
        client.post(f"/admin/reparse/{seeded_media_book}")

    response = client.get(f"/books/{seeded_media_book}/chapters/1/text")
    assert response.status_code == 200
    assert [block["type"] for block in response.json()["content_blocks"]] == ["paragraph", "table", "paragraph"]


def test_delete_book_removes_validated_media_directory(client, seeded_media_book):
    """Deleting a book must also remove its validated per-book media directory."""
    media_dir = Path(main.PDF_MEDIA_DIR) / str(seeded_media_book)
    assert media_dir.is_dir()

    response = client.delete(f"/books/{seeded_media_book}")

    assert response.status_code == 200
    assert not media_dir.exists()


async def make_test_db(tmp_path):
    original_db_path = database.DB_PATH
    database.DB_PATH = str(tmp_path / "media.db")
    try:
        await database.init_db()
        db = await database.get_db()
    finally:
        database.DB_PATH = original_db_path
    book_id = await database.insert_book(db, "Media Test", None, "media.pdf")
    await database.insert_chapters(
        db,
        book_id,
        [{"number": 1, "title": "Chapter 1", "start_page": 1, "text_content": "One\n\nTwo"}],
    )
    chapter_id = (await database.list_chapters(db, book_id))[0]["id"]
    return db, book_id, chapter_id


def sample_media(**overrides):
    media = {
        "media_type": "image",
        "source_page": 12,
        "page_order": 0,
        "after_para_index": 0,
        "bbox": [72.0, 210.0, 540.0, 490.0],
        "file_path": "generated.png",
        "width": 936,
        "height": 560,
        "caption": "Figure 2. Example architecture",
        "content_hash": "a" * 64,
    }
    media.update(overrides)
    return media


def sample_media_rows():
    return [
        sample_media(source_page=13, page_order=1, after_para_index=2, content_hash="b" * 64),
        sample_media(source_page=12, page_order=0, after_para_index=0),
    ]


def write_png(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    return path.resolve()


def test_chapter_media_round_trip_preserves_order(tmp_path):
    async def scenario():
        db, book_id, chapter_id = await make_test_db(tmp_path)
        try:
            await database.insert_chapter_media(db, book_id, chapter_id, sample_media_rows())
            rows = await database.list_chapter_media(db, book_id, chapter_id)
            assert [(r["after_para_index"], r["page_order"]) for r in rows] == [(0, 0), (2, 1)]
            assert rows[0]["bbox"] == [72.0, 210.0, 540.0, 490.0]
            assert "bbox_json" not in rows[0]
        finally:
            await db.close()

    asyncio.run(scenario())


def test_chapter_media_rows_cascade_on_chapter_delete(tmp_path):
    async def scenario():
        db, book_id, chapter_id = await make_test_db(tmp_path)
        try:
            await database.insert_chapter_media(db, book_id, chapter_id, sample_media_rows())
            await database.delete_chapters(db, book_id)
            assert await database.list_chapter_media(db, book_id, chapter_id) == []
        finally:
            await db.close()

    asyncio.run(scenario())


def test_finalize_book_media_moves_only_files_from_temp_root(tmp_path):
    from services.pdf_media_service import finalize_book_media

    temp_root = tmp_path / "temp"
    media_root = tmp_path / "media"
    source = write_png(temp_root / "candidate.png")
    chapters = [{"media": [{**sample_media(), "temporary_file_path": str(source)}]}]
    finalized = finalize_book_media(media_root, 7, [{"id": 11}], chapters, temp_root=temp_root)
    chapter_id, media = finalized[0]
    final_path = Path(media[0]["file_path"])
    assert chapter_id == 11
    assert final_path.is_file()
    assert final_path.parent == (media_root / "7").resolve()
    assert final_path.name == f"image-p12-0-{'a' * 8}.png"
    assert "temporary_file_path" not in media[0]
    assert not source.exists()


def test_finalize_book_media_rejects_source_outside_temp_root(tmp_path):
    from services.pdf_media_service import finalize_book_media

    temp_root = tmp_path / "temp"
    source = write_png(tmp_path / "outside.png")
    chapters = [{"media": [{**sample_media(), "temporary_file_path": str(source)}]}]
    with pytest.raises(ValueError):
        finalize_book_media(tmp_path / "media", 7, [{"id": 11}], chapters, temp_root=temp_root)
    assert source.is_file()


def test_finalize_book_media_rejects_chapter_count_mismatch_before_move(tmp_path):
    from services.pdf_media_service import finalize_book_media

    temp_root = tmp_path / "temp"
    media_root = tmp_path / "media"
    first_source = write_png(temp_root / "first.png")
    trailing_source = write_png(temp_root / "trailing.png")
    chapters = [
        {"media": [{**sample_media(), "temporary_file_path": str(first_source)}]},
        {"media": [{**sample_media(page_order=1), "temporary_file_path": str(trailing_source)}]},
    ]

    with pytest.raises(ValueError):
        finalize_book_media(media_root, 7, [{"id": 11}], chapters, temp_root=temp_root)

    assert first_source.is_file()
    assert trailing_source.is_file()
    assert not media_root.exists()


def test_remove_book_media_removes_valid_book_directory(tmp_path):
    from services.pdf_media_service import remove_book_media

    media_root = tmp_path / "media"
    write_png(media_root / "7" / "image.png")
    remove_book_media(media_root, 7)
    assert not (media_root / "7").exists()


def test_remove_book_media_logs_filesystem_errors(tmp_path, monkeypatch, caplog):
    import services.pdf_media_service as media_service

    media_root = tmp_path / "media"
    write_png(media_root / "7" / "image.png")

    def fail_remove(_path):
        raise OSError("locked")

    monkeypatch.setattr(media_service.shutil, "rmtree", fail_remove)
    media_service.remove_book_media(media_root, 7)
    assert "Failed to remove PDF media directory" in caplog.text


def test_remove_book_media_cannot_escape_media_root(tmp_path):
    from services.pdf_media_service import remove_book_media

    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises((TypeError, ValueError)):
        remove_book_media(tmp_path / "media", "../outside")
    assert outside.is_dir()


def test_reader_tools(client, fake_provider, monkeypatch):
    assert client.get("/notebook").status_code == 200
    assert "quiz_attempts" in client.get("/books").json()[0]
    assert client.get("/books/999999/original").status_code == 404
    assert client.post("/coach", json={"text": "ice", "language": "Hinglish"}).json() == {"answer": "No evidence"}
    assert "Hinglish" in fake_provider.chat.await_args.kwargs["system"]
    assert client.post("/speech", json={"text": "a"*1201}).status_code == 422
    monkeypatch.delenv("FISH_API_KEY", raising=False)
    assert client.post("/speech", json={"text": "ice"}).status_code == 503
    monkeypatch.setenv("FISH_API_KEY", "fixture")
    post = AsyncMock(return_value=Mock(content=b"mp3"))
    monkeypatch.setattr(main.httpx.AsyncClient, "post", post)
    result = client.post("/speech", json={"text": "ice"})
    assert result.content == b"mp3"
    assert post.await_args.kwargs["json"]["text"] == "ice"


def test_read_boundary(client, fake_provider):
    with sqlite3.connect(database.DB_PATH) as db:
        book = db.execute("INSERT INTO books(title,file_path) VALUES ('Test','test.pdf')").lastrowid
        for chapter in [1, 2, 3]:
            cid = db.execute("INSERT INTO chapters(book_id,number) VALUES (?,?)", (book,chapter)).lastrowid
            for i in [0, 1]:
                key = f"passage{chapter}{i}"
                db.execute("INSERT INTO paragraphs(book_id,chapter_id,para_index,para_hash,text,source_page) VALUES (?,?,?,?,?,?)",
                           (book, cid, i, key, key, chapter))
    payload = {"book_id": book, "chapter_num": 2, "message": "recap", "session_id": "bounded",
               "context": {"visible_hash": "passage20"}}
    result = client.post("/chat", json=payload).json()
    assert {s["text"] for s in result["sources"]} == {"passage10", "passage11", "passage20"}
    assert "passage21" not in fake_provider.chat.await_args.kwargs["system"]
    assert client.get(f"/books/{book}/chat/bounded").json()[-1]["sources"] == result["sources"]
    payload["context"] = {}
    assert all(s["chapter"] == 1 for s in client.post("/chat", json=payload).json()["sources"])
    assert len(fake_provider.chat.await_args.args[0]) == 1
    payload["context"] = {"pdf_page": 2}
    assert {s["page"] for s in client.post("/chat", json=payload).json()["sources"]} == {1}


def test_lab_and_search(client, fake_provider):
    assert client.post("/lab", json={"task":"Role-play","material":"Interview"}).json()["answer"] == "No evidence"
    assert client.post("/lab", json={"task":"Wrong","material":"Test"}).status_code == 422
    assert client.get("/books/1/find", params={"q":"A"}).status_code == 422
    assert client.get("/books/1/find", params={"q":"chapter"}).status_code == 200


def test_sarvam_is_explicit(monkeypatch):
    from ai_provider import registry
    monkeypatch.setattr(registry, "_active_provider", None)
    monkeypatch.setattr(registry, "_config", {})
    monkeypatch.setenv("PAGEMIND_TEXT_PROVIDER", "sarvam")
    monkeypatch.setenv("SARVAM_API_KEY", "fixture")
    monkeypatch.delenv("SARVAM_TEXT_MODEL", raising=False)
    info = registry.get_provider_info()
    assert info["base_url"] == "https://api.sarvam.ai/v2"
    assert info["text_model"] == "sarvam-105b-conversations"


def test_fal_is_opt_in(monkeypatch, tmp_path):
    from services import image_service as images
    monkeypatch.setenv("PAGEMIND_IMAGE_PROVIDER", "off")
    monkeypatch.setenv("FAL_KEY", "fixture")
    monkeypatch.setattr(images, "STORAGE_IMAGES_DIR", str(tmp_path))
    post = AsyncMock(return_value=Mock(json=lambda: {"images":[{"url":"https://example.invalid/img"}]}))
    monkeypatch.setattr(images.httpx.AsyncClient, "post", post)
    monkeypatch.setattr(images.httpx.AsyncClient, "get", AsyncMock(return_value=Mock(content=bytes.fromhex("ffd8"))))
    with pytest.raises(ValueError):
        asyncio.run(images.generate_scene_image("garden"))
    post.assert_not_awaited()
    monkeypatch.setenv("PAGEMIND_IMAGE_PROVIDER", "fal")
    result = asyncio.run(images.generate_scene_image("garden"))
    assert (tmp_path / Path(result).name).exists()
    post.assert_awaited_once()


def test_layout_survives_upload_copy_and_reparse(client, media_storage, monkeypatch):
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((65, 95), "Chapter 1", fontsize=21)
        page.insert_text((65, 132), "Use the following advice when you meet someone.", fontsize=11)
        page.insert_text((65, 175), "Set the tone", fontsize=13, fontname="hebo")
        page.insert_text((65, 205), "These points will help you get started.", fontsize=11)
        for y, text in [(231, "Ask one question"), (259, "Listen closely")]:
            page.insert_text((76, y), chr(183), fontsize=11)
            page.insert_text((101, y), text, fontsize=11)
        page.insert_text((65, 309), "Another approach", fontname="hebo", fontsize=17)
        page.insert_text((65, 342), "The figure below shows our process.", fontsize=11)
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 180, 100), False)
        pix.clear_with(110)
        page.insert_image(fitz.Rect(66, 366, 246, 466), pixmap=pix)
        page.insert_text((65, 497), "Figure 1. Practice and reflection.", fontsize=11)
        payload = doc.tobytes()
    original = client.post("/books/upload", files={"file":("Guide.pdf", payload, "application/pdf")}).json()["id"]
    index = AsyncMock()
    monkeypatch.setenv("PAGEMIND_AUTO_INDEX", "1")
    monkeypatch.setattr(main.rag, "auto_index_book_background", index)
    duplicate = client.post(f"/books/{original}/reader-copy").json()["id"]
    assert duplicate != original
    index.assert_not_awaited()
    page_note = {"book_id":duplicate, "chapter_id":1, "para_hash":"pdf-1-abc", "note_text":"Saved", "emojis":[]}
    assert client.post(f"/books/{duplicate}/annotations",json=page_note).status_code == 200
    for book in [original, duplicate]:
        response = client.get(f"/books/{book}/chapters/1/text").json()
        blocks = response["content_blocks"]
        assert [b["type"] for b in blocks] == [
            "paragraph", "heading", "paragraph", "list", "heading", "paragraph", "image", "paragraph"
        ]
        assert [item["text"] for item in blocks[3]["items"]] == ["Ask one question", "Listen closely"]
        assert blocks[-1]["text"].startswith("Figure 1")
        if book == original:
            assert client.post(f"/admin/reparse/{duplicate}").status_code == 200
    assert client.get(f"/books/{duplicate}/annotations").json()[0]["chapter_num"] == 1
    assert client.get(f"/books/{original}/annotations").json() == []


def sample_epub(version=3, chapter=None, encrypted_uri=None):
    from io import BytesIO
    from zipfile import ZipFile

    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        if encrypted_uri:
            archive.writestr("META-INF/encryption.xml",
                             f'<encryption><CipherReference URI="{encrypted_uri}"/></encryption>')
        archive.writestr("META-INF/container.xml", """
            <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">
              <rootfiles><rootfile full-path="OPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles>
            </container>""")
        nav = ('<item id="toc" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>'
               if version == 3 else '<item id="toc" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
        archive.writestr("OPS/book.opf", f"""
            <package xmlns="http://www.idpf.org/2007/opf" version="{version}.0">
              <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
                <dc:title>Conversations &amp; Café</dc:title><dc:creator>Sam</dc:creator>
              </metadata>
              <manifest>{nav}
                <item id="last" href="end.xhtml" media-type="application/xhtml+xml"/>
                <item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>
                <item id="first" href="text/one.xhtml" media-type="application/xhtml+xml"/>
                <item id="img" href="test%20image.png" media-type="image/png"/>
              </manifest>
              <spine toc="toc"><itemref idref="cover"/><itemref idref="first"/><itemref idref="last"/></spine>
            </package>""")
        if version == 3:
            archive.writestr("OPS/nav.xhtml", '<html><body><nav><a href="end.xhtml#end">Recap</a></nav></body></html>')
        else:
            archive.writestr("OPS/toc.ncx", """
                <ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap><navPoint>
                  <navLabel><text>Recap</text></navLabel><content src="end.xhtml"/>
                </navPoint></navMap></ncx>""")
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 180, 100), False)
        pix.clear_with(155)
        archive.writestr("OPS/test image.png", pix.tobytes("png"))
        archive.writestr("OPS/cover.xhtml", '<html><body><img src="test%20image.png" alt="Cover"/></body></html>')
        archive.writestr("OPS/text/one.xhtml", chapter or """
            <html xmlns="http://www.w3.org/1999/xhtml"><body>
              <h1>Introductions</h1><p>Make a <em>good</em>&nbsp;impression.</p>
              <h2>Start here</h2><ul><li>Listen closely</li><li><p>Ask questions</p></li></ul>
              <img src="../test%20image.png" alt="Practice"/>
              <blockquote><p>Take turns.</p></blockquote><ol start="3"><li>Repeat</li></ol>
              <script>ignored()</script><img src="https://example.invalid/pixel.png"/>
            </body></html>""")
        archive.writestr("OPS/end.xhtml", '<html><body><p id="end">Try this tomorrow.</p></body></html>')
    return output.getvalue()


@pytest.mark.parametrize("version", [2, 3])
def test_epub_reader(client, media_storage, version):
    data = sample_epub(version, encrypted_uri='OPS/fonts/font.otf')
    upload = client.post("/books/upload", files={"file": ("Guide.EPUB", data, "application/epub+zip")})
    assert upload.status_code == 200, upload.text
    book = upload.json()
    assert book["format"] == "epub" and book["chapters_count"] == 2
    assert (book["title"], book["author"]) == ("Conversations & Café", "Sam")
    url = f"/books/{book['id']}"
    assert client.get(url).json()["format"] == "epub"
    assert next(b for b in client.get("/books").json() if b["id"] == book["id"])["format"] == "epub"
    original = client.get(url + "/original")
    assert original.headers["content-type"] == "application/epub+zip" and original.content == data
    chapters = client.get(url + "/chapters").json()
    assert [c["title"] for c in chapters] == ["Introductions", "Recap"]
    assert client.get(url + "/find?q=tomorrow").json()[0]["page"] is None
    copy = client.post(url + "/reader-copy").json()
    assert copy["format"] == "epub"
    assert client.post(f"/admin/reparse/{copy['id']}").status_code == 200
    for item in (book, copy):
        response = client.get(f"/books/{item['id']}/chapters/1/text").json()
        blocks = response["content_blocks"]
        assert [b["type"] for b in blocks] == ["image", "paragraph", "heading", "list", "image", "quote", "list"]
        assert blocks[1]["text"] == "Make a good impression."
        assert blocks[2]["level"] == 2
        assert [i["text"] for i in blocks[3]["items"]] == ["Listen closely", "Ask questions"]
        assert blocks[4]["caption"] == "Practice"
        assert blocks[6]["items"][0]["marker"] == "3."
        assert len(list((media_storage / "pdf-media" / str(item["id"])).glob("*.png"))) == 2


def test_invalid_epub_cleanup(client, media_storage):
    for data in (
        b"broken",
        sample_epub(chapter="<html>"),
        sample_epub(chapter='<!DOCTYPE html [<!ENTITY bad "bad">]><html/>'),
        sample_epub(encrypted_uri="OPS/text/one.xhtml"),
    ):
        response = client.post("/books/upload", files={"file": ("bad.epub", data, "application/epub+zip")})
        assert response.status_code == 400 and "EPUB" in response.json()["detail"]
        assert not list((media_storage / "books").iterdir())


def test_unreadable_pdf_explains_error_without_saving_book(media_storage):
    with fitz.open() as doc:
        doc.new_page().insert_text((60, 80), "Private passage")
        locked = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="pass")
    with fitz.open() as doc:
        doc.new_page()
        blank = doc.tobytes()
    before = asyncio.run(persisted_text_counts())
    with TestClient(app) as api:
        for data, message in [(b"", "empty"), (b"broken", "PDF"), (locked, "password"),
                              (sample_epub(), "PDF"), (blank, "text")]:
            response = api.post("/books/upload", files={"file": ("bad.PDF", data, "application/pdf")})
            assert response.status_code == 400, response.text
            assert message in response.json()["detail"]
    assert not list((media_storage / "books").iterdir())
    assert before == asyncio.run(persisted_text_counts())


def test_find_unicode_repeats_and_chapter_scope(client, media_storage):
    data = sample_epub(chapter="""<html><body><h1>Start</h1>
        <p>Meet at the Café.</p><p>Meet at the Café.</p><p>100% sure tomorrow.</p>
        </body></html>""")
    book = client.post("/books/upload", files={"file": ("demo.epub", data)}).json()
    url = f"/books/{book['id']}/find"
    results = client.get(url, params={"q": "  CAFÉ  "}).json()
    assert [r["para_index"] for r in results] == [0, 1]
    assert results[0]["para_hash"] == results[1]["para_hash"]
    assert len(client.get(url, params={"q": "tomorrow"}).json()) == 2
    scoped = client.get(url, params={"q": "tomorrow", "chapter": 2}).json()
    assert [r["chapter"] for r in scoped] == [2]
    assert client.get(url, params={"q": "   "}).status_code == 422
    assert client.get(url, params={"q": "%%"}).json() == []
    assert client.get(url, params={"q": "tomorrow", "chapter": 0}).status_code == 422


def test_edit_details_rejects_blank_title_and_clears_author(client, media_storage):
    book = client.post("/books/upload", files={"file": ("title.epub", sample_epub())}).json()
    url = f"/books/{book['id']}"
    assert client.patch(url, json={"title": "   ", "author": "Other"}).status_code == 422
    assert client.get(url).json()["author"] == "Sam"
    assert client.patch(url, json={"author": ""}).status_code == 200
    assert client.patch(url, json={"title": "  A short book "}).status_code == 200
    saved = client.get(url).json()
    assert saved["title"] == "A short book" and not saved["author"]


def test_repeated_paragraph_does_not_duplicate_journal_entry(client, media_storage):
    data = sample_epub(chapter="<html><body><p>Same text</p><p>Same text</p></body></html>")
    book = client.post("/books/upload", files={"file": ("journal.epub", data)}).json()
    url = f"/books/{book['id']}"
    anchor = client.get(url + "/find?q=Same").json()[0]
    payload = {"book_id": book["id"], "chapter_id": 1, "para_hash": anchor["para_hash"],
               "note_text": "Remember", "emojis": []}
    assert client.post(url + "/annotations", json=payload).status_code == 200
    notes = client.get(url + "/annotations").json()
    assert len(notes) == 1 and notes[0]["paragraph_index"] == 0


@pytest.mark.parametrize("model", ["gpt-6-luna", "gpt-4o-mini"])
def test_chat_sampling_options(model):
    from ai_provider.openai_provider import OpenAICompatibleProvider

    provider = OpenAICompatibleProvider(text_model=model)
    provider._post = AsyncMock(return_value={"choices": [{"message": {"content": "ok"}}]})
    assert asyncio.run(provider.generate_text("Hello", system="Coach")) == "ok"
    payload = provider._post.await_args.args[1]
    assert [m["role"] for m in payload["messages"]] == ["system", "user"]
    if model == "gpt-6-luna":
        assert "temperature" not in payload
    else:
        assert payload["temperature"] == 0.7
