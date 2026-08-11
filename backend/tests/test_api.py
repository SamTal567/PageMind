import pytest
from fastapi.testclient import TestClient
import sys
import os

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from main import app
from rag import _normalize_embedding_dim
from services.image_service import _extract_character_entity_name

client = TestClient(app)


def test_health_endpoint():
    """Verify backend health endpoint returns 200 OK."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "pagemind-api"


def test_list_books_endpoint():
    """Verify listing books returns 200 OK and a list."""
    response = client.get("/books")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_single_book_endpoint():
    """Verify fetching single book returns 200 or 404 cleanly."""
    response = client.get("/books/1")
    assert response.status_code in (200, 404)


def test_slang_scan_endpoint():
    """Verify slang scan endpoint accepts valid payload and returns 200 or 404."""
    response = client.post("/slang/scan", json={"book_id": 1, "chapter_id": 1})
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert "phrases" in response.json()


def test_quiz_generate_endpoint():
    """Verify quiz generation endpoint returns questions array."""
    response = client.post("/quiz/generate", json={"book_id": 1, "chapter_id": 1})
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert "questions" in response.json()


def test_quiz_submit_endpoint():
    """Verify quiz submit endpoint saves quiz score."""
    payload = {
        "book_id": 1,
        "chapter_id": 1,
        "score": 5,
        "total": 5,
        "answers": [{"question": "Q1", "correct": True}]
    }
    response = client.post("/quiz/submit", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["score"] == 5


def test_chat_endpoint():
    """Verify chat endpoint with dynamic session and chapter_num."""
    payload = {
        "book_id": 1,
        "session_id": "unit_test_session_999",
        "message": "Hello reading companion!",
        "chapter_num": 1
    }
    response = client.post("/chat", json=payload)
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert "content" in response.json()


def test_vector_dimension_normalizer():
    """Verify vector dimension normalization zero-pads or truncates to 1536."""
    short_vec = [0.1] * 768
    norm_short = _normalize_embedding_dim(short_vec, target_dim=1536)
    assert len(norm_short) == 1536
    assert norm_short[0] == 0.1
    assert norm_short[768] == 0.0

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


def test_gallery_endpoints():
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
    assert isinstance(list_resp.json(), list)

    del_resp = client.delete(f"/gallery/{ent_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["ok"] is True
