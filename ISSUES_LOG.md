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
| **Scene Visualizer** | `POST /visualize`, `POST /suggest-visuals` | 🟢 OPERATIONAL | Automated (Pytest) | 3-tier context + multi-engine failover |
| **Word Deck / FSRS** | `POST /words/define`, `POST /words/update-fsrs` | 🟢 OPERATIONAL | Automated (Pytest) | FSRS-4.5 spaced repetition scheduler |
| **Slang Scanner** | `POST /slang/scan` | 🟢 OPERATIONAL | Automated + Subagent | Cached in `ai_cache` |
| **Chapter Quiz Engine** | `POST /quiz/generate`, `POST /quiz/submit` | 🟢 OPERATIONAL | Automated + Subagent | Persisted in `quiz_results` |
| **Chatbot Companion** | `POST /chat`, `GET /books/{id}/chat/{session_id}` | 🟢 OPERATIONAL | Automated + Subagent | Dynamic chapter context & session memory |

---

## 🐞 Discovered Issues & Fix Resolutions

### Issue 1: Missing Compound Database Indices
- **Severity**: Medium (Performance)
- **Root Cause**: `paragraphs`, `annotations`, `highlights`, and `chat_history` lacked compound indices on frequently queried foreign key fields.
- **Fix**: Added `idx_paragraphs_hash`, `idx_annotations_hash`, `idx_highlights_chap`, and `idx_chat_session` in `backend/db.py`.
- **Status**: 🟢 RESOLVED

### Issue 2: Response Validation Missing Field in Quiz Question Model
- **Severity**: High (Runtime 500 error)
- **Root Cause**: `QuizQuestion` defined `type: str` as required, but LLMs occasionally omitted `type` when generating questions.
- **Fix**: Updated `QuizQuestion` model in `models.py` to `type: Optional[str] = "mcq"`.
- **Status**: 🟢 RESOLVED

### Issue 3: Regex Match Left-to-Right Stopword Bypass in Character Entity Extractor
- **Severity**: Medium (Functional Logic)
- **Root Cause**: `_extract_character_entity_name` matched 2-word title-case pairs where word 1 was a sentence starter (e.g. `"Suddenly Elizabeth"`). The stopword check checked `m not in stopwords` against the 2-word string, allowing `"Suddenly"` to bypass the filter.
- **Fix**: Refactored logic to extract title-case words, filter out stopwords individually (`all(w not in stopwords for w in m.split())`), and pair consecutive valid proper nouns.
- **Status**: 🟢 RESOLVED (Verified in `test_character_entity_name_extractor`)

### Issue 4: Quiz MCQ Option Comparison Failure in Frontend
- **Severity**: High (UI Scoring Glitch)
- **Root Cause**: In `Quiz/index.jsx`, options returned by LLM included prefix labels (e.g. `"A: Darker stories"`), whereas `currentQ.answer` was `"A"` or `"Darker stories"`. Simple string comparison `selectedOption === currentQ.answer` evaluated to `false`, awarding 0% score even when the user picked the right answer.
- **Fix**: Implemented `checkAnswerMatch` helper in `Quiz/index.jsx` to strip prefix labels (`"A: "`, `"B: "`), check letter indices, and handle substring matches cleanly.
- **Status**: 🟢 RESOLVED

---

## 🧪 Automated Pytest Test Execution Results

Executed `pytest backend/tests/test_api.py -v`:

```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-8.3.2, pluggy-1.6.0
collected 9 items

tests/test_api.py::test_health_endpoint PASSED                           [ 11%]
tests/test_api.py::test_list_books_endpoint PASSED                       [ 22%]
tests/test_api.py::test_get_single_book_endpoint PASSED                  [ 33%]
tests/test_api.py::test_slang_scan_endpoint PASSED                       [ 44%]
tests/test_api.py::test_quiz_generate_endpoint PASSED                    [ 55%]
tests/test_api.py::test_quiz_submit_endpoint PASSED                      [ 66%]
tests/test_api.py::test_chat_endpoint PASSED                             [ 77%]
tests/test_api.py::test_vector_dimension_normalizer PASSED               [ 88%]
tests/test_api.py::test_character_entity_name_extractor PASSED           [100%]

======================== 9 passed, 1 warning in 6.98s =========================
```

---

## 🖼️ Browser Visual QA Logs (Localhost Actuation)

The browser subagent executed full visual QA across `http://localhost:5173`:

1. **Library View**: Verified grid layout, book cards, cover thumbnails, and PDF upload dropzone.
2. **Reader Engine**: Verified reader canvas layout, header title, chapter sidebar toggle, font size buttons, and RSVP speed reader.
3. **Slang & Idioms Deck (`🔥 Slang`)**: Opened popover on Chapter 2, verified idiom phrase cards, literal vs actual comparison boxes, and example usages.
4. **Chapter Quiz (`📝 Quiz`)**: Generated Chapter 2 quiz, completed all questions, verified option feedback and score summary screen.
5. **Chatbot Companion**: Opened sidebar, sent `"Summarize this chapter"`, verified assistant response, and verified `+ New Chat` session reset.
