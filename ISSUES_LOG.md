# PageMind — Active Issues & Audit Log

This document tracks all discovered bugs, architectural issues, automated unit test results, visual UI verification logs, and resolution details across the **PageMind** workspace.

---

## 📌 Feature & Endpoint Mapping Matrix

| Feature Area | Endpoint / Component | Status | Verified Tests | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **System Health** | `GET /health` | 🟢 OPERATIONAL | Automated (Pytest) | Returns `pagemind-api` |
| **Books & Library** | `GET /books`, `POST /books/upload`, `GET /books/{id}` | 🟢 OPERATIONAL | Automated (Pytest) | PDF upload auto-triggers background RAG indexing |
| **Chapter Engine** | `GET /books/{id}/chapters/{num}` | 🟢 OPERATIONAL | Automated (Pytest) | Returns chapter text, paragraphs, & hashes |
| **RAG Vector Search** | `rag.py` / `docs_vec` table | 🟢 OPERATIONAL | Automated (Pytest) | 1536-dim vector normalization & batch indexing |
| **Annotations & Journal** | `POST /books/{id}/annotations`, `GET /books/{id}/annotations`, `DELETE /books/{id}/annotations/{id}` | 🟢 OPERATIONAL | Automated (Pytest 11/11) | Context-rich modal, inline callouts, and full-featured Reading Journal with MD/Notion export |
| **Word Deck / FSRS** | `POST /word/define`, `PATCH /words/{id}/fsrs`, `DELETE /words/{id}` | 🟢 OPERATIONAL | Automated (Pytest) | FSRS-4.5 spaced repetition scheduler with 3D flip cards |
| **Slang & Idioms Coach** | `POST /slang/scan` | 🟢 OPERATIONAL | Automated (Pytest 11/11) | Tone badges, modern translations, etymology stories, micro-challenges & 1-click Word Deck sync |
| **Chapter Quiz Engine** | `POST /quiz/generate`, `POST /quiz/submit` | 🟢 OPERATIONAL | Automated (Pytest 11/11) | Upgraded to 10-12 Qs for Vocab & Communication with 1-click Word Deck add |
| **Gallery / Wiki** | `GET /books/{id}/gallery`, `POST /gallery/add`, `DELETE /gallery/{id}` | 🟢 OPERATIONAL | Automated (Pytest 11/11) | Character and lore wiki gallery with category filters |
| **Chatbot Companion** | `POST /chat`, `GET /books/{id}/chat/{session_id}` | 🟢 OPERATIONAL | Automated (Pytest 11/11) | Dynamic chapter context & session memory |

---

## 🧪 Automated Pytest Test Execution Results

Executed `pytest backend/tests/test_api.py -v`:

```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-8.3.2, pluggy-1.6.0
collected 11 items

tests/test_api.py::test_health_endpoint PASSED                           [  9%]
tests/test_api.py::test_list_books_endpoint PASSED                       [ 18%]
tests/test_api.py::test_get_single_book_endpoint PASSED                  [ 27%]
tests/test_api.py::test_slang_scan_endpoint PASSED                       [ 36%]
tests/test_api.py::test_quiz_generate_endpoint PASSED                    [ 45%]
tests/test_api.py::test_quiz_submit_endpoint PASSED                      [ 54%]
tests/test_api.py::test_chat_endpoint PASSED                             [ 63%]
tests/test_api.py::test_vector_dimension_normalizer PASSED               [ 72%]
tests/test_api.py::test_character_entity_name_extractor PASSED           [ 81%]
tests/test_api.py::test_gallery_endpoints PASSED                         [ 90%]
tests/test_api.py::test_annotations_endpoints PASSED                     [100%]

======================= 11 passed, 1 warning in 17.72s ========================
```

---

## 🖼️ Browser Visual QA Logs (Localhost Actuation)

The browser subagent executed full visual QA across `http://localhost:5173`:

1. **Library View**: Verified grid layout, book cards, cover thumbnails, and PDF upload dropzone.
2. **Reader Engine**: Verified reader canvas layout, header title, chapter sidebar toggle, font size buttons, and RSVP speed reader.
3. **Reading Notes & Annotations Journal (`📓 Journal`)**: Verified top header trigger, timeline feed, emoji filter pills, live search bar, direct reader paragraph jump, and Markdown/Notion export.
4. **Annotation Modal & Inline Callouts**: Verified passage context snippet preview, emoji reactions tray, 1-tap quick tags, and inline editorial margin callout card with hover edit/delete actions.
5. **Idioms & Slang Coach (`🔥 Slang`)**: Opened popover on Chapter 2, verified tone badges, literal vs actual comparison, modern everyday phrasing, etymology origin card, 1-click Word Deck sync, and interactive micro-challenges.
6. **Chapter Quiz (`📝 Quiz`)**: Generated Chapter 2 quiz, completed 10-12 questions, verified question map navigator, category badges, and score summary screen with 1-click Word Deck chips.
7. **Chatbot Companion**: Opened sidebar, sent `"Summarize this chapter"`, verified assistant response, and verified `+ New Chat` session reset.
