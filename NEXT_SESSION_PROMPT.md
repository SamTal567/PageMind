# Context for New AI Session: PageMind (100% Native PDF-First AI Reading Companion)

## 📌 1. Project Identity & Architecture
- **Repository:** https://github.com/SamTal567/PageMind (Branch: `main`)
- **Type:** 100% Native PDF-First AI Reading Companion.
- **Frontend:** React 19, Vite, Zustand, CSS Modules, `@tanstack/react-virtual`, `ts-fsrs`. Editorial/magazine luxury typography (`Cormorant Garamond`, `Lora`, `Plus Jakarta Sans`).
- **Backend:** FastAPI (Python 3.12+), PyMuPDF (`fitz`), `aiosqlite` (SQLite), `sqlite-vec` (vector extension for local RAG embeddings).
- **AI Layer:** Provider-agnostic abstraction (`backend/ai_provider/`) supporting OpenAI, Google Gemini, OpenRouter, and Ollama.
- **Image Engines:** Hybrid failover: Active Provider -> Pollinations FLUX -> Dezgo -> Unsplash Fallback -> SVG Canvas.

---

## 🗄️ 2. SQLite Database Schema & Tables
SQLite database is at `./pagemind.db` (initialized in `backend/db.py`):
1. `books`: Metadata (`id`, `title`, `author`, `total_pages`, `cover_image_path`, `progress_chapter`, `progress_page`, `progress_percent`).
2. `chapters`: Extracted chapters (`id`, `book_id`, `chapter_num`, `title`, `start_page`, `end_page`, `text_content`).
3. `paragraphs`: Chunked text units (`id`, `book_id`, `chapter_id`, `para_index`, `para_hash`, `text_content`).
4. `highlights`: Color selections (`id`, `book_id`, `chapter_id`, `para_hash`, `color`, `selected_text`, `note`).
5. `annotations`: Notes and emoji reactions (`id`, `book_id`, `para_hash`, `chapter_id`, `note_text`, `emojis`).
6. `bookmarks`: Chapter/page bookmarks (`id`, `book_id`, `chapter_num`, `page_number`, `label`).
7. `word_deck`: Spaced repetition flashcards (`id`, `book_id`, `chapter_id`, `word`, `definition`, `part_of_speech`, `book_sentence`, `examples`, `due`, `stability`, `difficulty`, `reps`, `lapses`, `state`).
8. `images` & `chapter_visuals`: Visualizer image metadata, prompts, and paragraph mappings.
9. `gallery`: Character & World Wiki cards (`id`, `book_id`, `entity_name`, `entity_type`, `image_path`, `bio`).
10. `quiz_results`: Historical quiz attempts and scores (`id`, `book_id`, `chapter_id`, `score`, `total`, `answers_json`, `taken_at`).
11. `chat_history`: Multi-session conversation logs (`id`, `book_id`, `session_id`, `role`, `content`).
12. `ai_cache`: Token-saving cache for definitions, quizzes, and slang (`cache_key`, `feature_type`, `response_json`).
13. `docs_vec` (Virtual Table): 1536-dim paragraph embeddings powered by `sqlite-vec`.

---

## 🚀 3. Status of All Roadmap Features (Tasks 1 to 11)

### ✅ Completed & Verified Tasks:
- **Task 1 (PDF Engine / Parser):**
  - 3-tier cascade parsing (TOC Bookmarks -> Font heuristics -> 15-page fallback). Drop-cap merging (`_merge_drop_caps`), header/footer stripping, exact PyMuPDF bounding-box heading detection, and page caching for 2x parsing speedup.
- **Task 2 (AI Provider Abstraction Layer & `sqlite-vec` RAG):**
  - Unified `BaseAIProvider` with adapters for OpenAI (`openai_provider.py`) and Gemini (`gemini_provider.py`). `GET/POST /settings/ai` endpoints. RAG pipeline with L2 normalization, 1536-dim zero-padding, and exponential retry backoff.
- **Task 3 (Reader Engine & RSVP Speed Reader):**
  - Reflow reader with TanStack virtualizer, debounced scroll persistence, dynamic punctuation-aware RSVP speed reader (clause & sentence delay multipliers), and tap-to-play/pause.
- **Task 4 (3-Color Highlight, Annotations & Reading Journal):**
  - Context-rich Annotations modal with passage snippet preview (`Cormorant Garamond`), curated emoji reaction tray, 1-tap quick tags (`#insight`, `#favorite`, `#character`, `#theme`, `#question`), and inline editorial margin callout cards.
  - Dedicated **Reading Notes & Annotations Journal** drawer with live search, emoji reaction filter pills, chapter selectors, direct reader jumping, and 1-click **Export to Markdown (`.md`)** & **Copy for Notion/Obsidian**.
- **Task 5 (AI Word Deck & `ts-fsrs` Spaced Repetition):**
  - Contextual dictionary definitions cached in `ai_cache`. Word deduplication across chapters, 3D flip card layout, "All Words" vs "Due Now" filter tabs, and `DELETE /words/{id}` with `ts-fsrs` scheduling (`Again`, `Hard`, `Good`, `Easy`).
- **Task 6 (AI Scene Visualizer):**
  - *Paused for now to prioritize reading & vocabulary tools.* Auto-generation in `useChapterVisuals.js` disabled and "Visualise" removed from active `HighlightMenu.jsx`.
- **Task 7 (Idioms, Slang & Cultural Expressions Coach):**
  - `POST /slang/scan` (14k context) generating rich tone badges (`💼 Workplace`, `🎭 Humorous`, `🏛️ Literary`, `💬 Casual`), plain modern translations, fascinating etymology/origin stories, practical conversation use case tips, and interactive **"🎯 Test Yourself" micro-challenges**.
  - **1-Click "➕ Add to Word Deck"** button directly syncing idioms to the `ts-fsrs` spaced repetition deck.
- **Task 8 (Vocabulary & Communication Quiz Engine):**
  - Upgraded to 10–12 questions focusing on 5 archetypes: `Word Nuance`, `Real-World Communication`, `Diction Upgrade`, `Natural Collocation`, and `Subtext & Rhetoric`.
  - Added question map navigator, distinct category badges, and 1-click **"➕ Add to Word Deck"** button syncing directly to `ts-fsrs` spaced repetition.
- **Task 9 (Character & World Wiki Gallery):**
  - Character and lore cards (`GET /books/{id}/gallery`, `POST /gallery/generate-bio`), category filter tabs (`All`, `Characters`, `Locations`, `World Lore`), image error fallback, and local disk image cleanup on deletion.
- **Task 10 (RAG Reading Companion Chatbot):**
  - `sqlite-vec` RAG search + active chapter context anchor. Multi-session memory with formatted markdown message rendering and `DELETE /books/{id}/chat/{session_id}` session resets.

### ⏳ Remaining Roadmap Item:
- **Task 11 (Deployment Readiness & PWA):**
  - Hardcoded `baseURL` in `frontend/src/api/client.js` -> needs dynamic `VITE_API_URL`.
  - Missing `frontend/public/manifest.json` and `frontend/public/favicon.svg` for PWA installability.
  - Configurable CORS in `backend/main.py`.
  - Cache purge endpoint `POST /cache/clear`.

---

## 🛠️ 4. Key File Layout & Locations
PageMind/ ├── backend/ │ ├── ai_provider/ # BaseAIProvider, OpenAI, Gemini, & Registry │ ├── services/ # image_service.py (multi-engine failover) │ ├── db.py # SQLite schema, CRUD, & sqlite-vec setup │ ├── main.py # FastAPI routes & lifespan │ ├── models.py # Pydantic request/response schemas │ ├── parser.py # 3-tier cascade PyMuPDF PDF parser │ ├── rag.py # sqlite-vec search & batch embeddings │ └── requirements.txt ├── frontend/ │ ├── src/ │ │ ├── api/ # Axios API clients (chat, quiz, highlights, wordDeck, etc.) │ │ ├── components/ # Reader, RSVP, WordDeck, SlangDeck, Quiz, Gallery, Chatbot │ │ ├── hooks/ # useRSVP, useHighlights, useTheme, useReadingMetrics │ │ └── store/ # Zustand stores (reader, book, ui, annotations) ├── ROADMAP.md # Master tracking roadmap ├── pagemind.db # SQLite database └── storage/ # Local PDF and generated image storage

---

## 🌐 5. Important Network & Device Context
- **Development Environment:** Windows OS, Node.js + Python 3.12.
- **Network / DNS:** Mobile tethering (Samsung USB) has known carrier DNS blocks on `huggingface.co`. The verified working image engine is **Pollinations FLUX** (`https://image.pollinations.ai/prompt/...`) and **Dezgo**.
- **Build Status:** Frontend builds cleanly (`npm run build` with 0 errors); backend compiles cleanly (`py_compile` with 0 errors). All commits are pushed to `SamTal567/PageMind` on GitHub.
