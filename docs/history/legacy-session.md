# Archived PageMind session

Historical snapshot only. Branch, schema, integrations, credits and verification claims below may be obsolete. Start at [AGENTS.md](../../AGENTS.md).

## 📌 1. Project Identity & Architecture
- **Repository:** https://github.com/SamTal567/PageMind (Branch: `main`, Latest commit: `f3410ff`)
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
    - Slang cache keys use format: `slang_v2_ch_{book_id}_{chapter_id}` (v2 since the upgrade).
    - Quiz cache keys use format: `quiz_v2_{book_id}_{chapter_id}`.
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
  - 🟡 Yellow (Quote), 🟢 Green (Vocab), 🌸 Pink (Visualize). Floating menu with viewport boundary clamping, deterministic hash fallbacks, multi-color nested span preservation, and `DELETE /books/{book_id}/highlights/{highlight_id}`.
  - **Upgraded Annotation Modal**: Context passage snippet preview in `Cormorant Garamond`, curated emoji reaction tray (`💭 🔥 ❤️ ⭐ 💡 🤔 😤 😂 🌟 📌`), 1-tap quick tags (`#insight`, `#favorite`, `#character`, `#theme`, `#question`), 1-click delete (`DELETE /books/{book_id}/annotations/{annotation_id}`).
  - **Inline Editorial Margin Callouts**: Theme-matched margin cards with accent border, emoji badge, and hover edit/delete.
  - **Reading Notes & Annotations Journal Drawer** (`frontend/src/components/Annotations/Journal.jsx`): Timeline feed, emoji filter pills, chapter selector, live search, 1-click smooth scroll-to-paragraph, 1-click **Export to Markdown (`.md`)** & **Copy for Notion/Obsidian**.
  - New endpoints: `DELETE /books/{book_id}/annotations/{annotation_id}` and `DELETE /books/{book_id}/annotations/para/{para_hash}`.
  - New API helper: `deleteAnnotation`, `deleteAnnotationByHash` in `frontend/src/api/annotations.js`.

- **Task 5 (AI Word Deck & `ts-fsrs` Spaced Repetition):**
  - Contextual dictionary definitions cached in `ai_cache`. Word deduplication across chapters, 3D flip card layout fixed (no overflow, scrollable body, pinned FSRS bar), "All Words" vs "Due Now" filter tabs, `DELETE /words/{id}` with `ts-fsrs` scheduling (`Again`, `Hard`, `Good`, `Easy`).
  - **Word Deck Card UI Bug Fixed**: Increased `min-height: 250px`, `overflow-y: auto` on `.cardBackBody`, `flex-shrink: 0` on `.fsrsBar` so FSRS rating buttons never overlap the definition.

- **Task 6 (AI Scene Visualizer — Paused):**
  - Backend API intact: `POST /visualize`, `POST /auto-visualize`, `POST /suggest-visuals`, `GET /books/{id}/chapters/{num}/visuals`.
  - `useChapterVisuals.js` now returns `{ visualMap: {}, generating: false }` immediately — **no DB or API call is made at all**.
  - `<InlineVisual>` render block in `ReaderContent.jsx` is commented out.
  - **Bug fixed**: Cached DB images were still loading on chapter open, causing (1) stale images appearing in reader and (2) chapter auto-scrolling to the bottom. Root cause: `onLoad={() => virtualizer.measure()}` triggered TanStack Virtual re-measurement after async image load, jumping scroll position. Fixed by fully disabling both the fetch and the render.
  - *To restore: uncomment the `getChapterVisuals` fetch in `useChapterVisuals.js` and the `<InlineVisual>` block in `ReaderContent.jsx`.*

- **Task 7 (Idioms, Slang & Cultural Expressions Coach — Upgraded):**
  - `POST /slang/scan` with 14k character context window. Cache key format: `slang_v2_ch_{book_id}_{chapter_id}`.
  - **Rich AI Response**: `tone_tag` (`💼 Workplace`, `🎭 Humorous`, `🏛️ Literary`, `💬 Casual`, `🇬🇧 British`, `🇺🇸 American`), `modern_equivalent`, `origin_story`, `best_use_case`, 2 examples, and `challenge` (MCQ scenario).
  - **Interactive Deck UI** (`frontend/src/components/SlangDeck/index.jsx`):
    - "📖 Expression Breakdown" tab: tone badge, 🛑 Literal vs 💡 Actual comparison, modern translation card, etymology card.
    - "🎯 Test Yourself" tab: multiple-choice micro-challenge per idiom with correct/incorrect validation and explanations.
    - **1-Click "➕ Add to Word Deck"**: Syncs any idiom to `ts-fsrs` deck via `defineWord()`.
    - Clickable progress bars, touch swipe, keyboard (`←`, `→`, `Space`, `Esc`).
  - **Bug Fix**: `scanSlang` in `frontend/src/api/slang.js` now accepts both positional `(bookId, chapterId)` and object `{ bookId, chapterId }` arguments to prevent `422` errors. Error `detail` arrays are properly unpacked to human-readable strings.
  - Pydantic models updated: `SlangCard` has `tone_tag`, `modern_equivalent`, `origin_story`, `best_use_case`, `examples`, `challenge`. New `SlangChallenge` model.

- **Task 8 (Vocabulary & Communication Quiz Engine — Upgraded):**
  - `POST /quiz/generate` generates **10–12 questions** across 5 archetypes: `Word Nuance`, `Real-World Communication`, `Diction Upgrade`, `Natural Collocation`, `Subtext & Rhetoric`. Cache key: `quiz_v2_{book_id}_{chapter_id}`.
  - **Quiz UI**: Question map navigator pills, distinct category badges, 1-click **"➕ Add to Word Deck"** on target words, completion screen with score and word review chips.

- **Task 9 (Character & World Wiki Gallery — Paused):**
  - Backend is fully functional: `GET /books/{id}/gallery`, `POST /gallery/generate-bio`, `POST /gallery/add`, `DELETE /gallery/{entity_id}`. `Gallery` component at `frontend/src/components/Gallery/` is complete with trading-card grid, category filters, bio modal, and deletion.
  - **`🌐 Wiki` button commented out** in `frontend/src/components/Reader/ReaderHeader.jsx` (see comment `🌐 Wiki button — paused for dedicated future enhancement`).
  - *Paused because auto-population is coupled to the Scene Visualizer (Task 6) — both will be resumed together. To restore: uncomment the Wiki button in `ReaderHeader.jsx` and re-enable auto-visualize in `useChapterVisuals.js`.*

- **Task 10 (RAG Reading Companion Chatbot):**
  - `sqlite-vec` RAG + active chapter context anchor. Multi-session memory, formatted markdown rendering, resizable sidebar, `+ New Chat` session reset, `DELETE /books/{id}/chat/{session_id}`.

---

### ⏳ Remaining Roadmap Item:
- **Task 11 (Deployment Readiness & PWA):**
  - `baseURL` in `frontend/src/api/client.js` is hardcoded → needs dynamic `VITE_API_URL` env variable.
  - Missing `frontend/public/manifest.json` and PWA icons for installability.
  - CORS in `backend/main.py` needs to be configurable via `.env`.
  - No cache purge endpoint (`POST /cache/clear`).
  - No centralized Axios error toast handling.

---

## 🧪 4. Automated Test Suite
Run with: `pytest backend/tests/test_api.py -v`

**Current status: 11/11 PASSING** (last verified: `2026-08-16`)
- `test_health_endpoint`
- `test_list_books_endpoint`
- `test_get_single_book_endpoint`
- `test_slang_scan_endpoint`
- `test_quiz_generate_endpoint`
- `test_quiz_submit_endpoint`
- `test_chat_endpoint`
- `test_vector_dimension_normalizer`
- `test_character_entity_name_extractor`
- `test_gallery_endpoints`
- `test_annotations_endpoints`

---

## 🛠️ 5. Key File Layout & Locations

```
PageMind/
├── backend/
│   ├── ai_provider/         # BaseAIProvider, OpenAI, Gemini, & Registry
│   ├── services/            # image_service.py (multi-engine failover)
│   ├── db.py                # SQLite schema, CRUD, & sqlite-vec setup
│   ├── main.py              # FastAPI routes & lifespan
│   ├── models.py            # Pydantic request/response schemas (SlangCard, SlangChallenge, etc.)
│   ├── parser.py            # 3-tier cascade PyMuPDF PDF parser
│   ├── rag.py               # sqlite-vec search & batch embeddings
│   └── tests/test_api.py    # 11-test pytest suite
├── frontend/src/
│   ├── api/
│   │   ├── annotations.js   # createAnnotation, listAnnotations, deleteAnnotation, deleteAnnotationByHash
│   │   ├── slang.js         # scanSlang (accepts positional or object args)
│   │   ├── wordDeck.js      # defineWord, getWordDeck, updateWordFsrs, deleteWordCard
│   │   └── ...
│   ├── components/
│   │   ├── Annotations/
│   │   │   ├── index.jsx       # Context-rich annotation modal with tags & emoji
│   │   │   ├── Journal.jsx     # Reading Notes & Annotations Journal drawer (NEW)
│   │   │   ├── Annotations.module.css
│   │   │   └── Journal.module.css (NEW)
│   │   ├── Reader/
│   │   │   ├── index.jsx           # Reader with Journal state & passage-to-annotations
│   │   │   ├── ReaderHeader.jsx    # Includes 📓 Journal button
│   │   │   ├── AnnotatedParagraph.jsx      # Inline editorial margin callouts
│   │   │   └── AnnotatedParagraph.module.css
│   │   ├── SlangDeck/
│   │   │   ├── index.jsx           # Upgraded: tabs, challenges, Word Deck sync
│   │   │   └── SlangDeck.module.css
│   │   ├── WordDeck/
│   │   │   ├── index.jsx
│   │   │   └── WordDeck.module.css  # Fixed: card overflow, FSRS bar pinned
│   │   ├── Quiz/
│   │   │   ├── index.jsx            # Upgraded: 10-12 Qs, word deck chips
│   │   │   └── Quiz.module.css
│   │   └── ...
│   ├── hooks/
│   │   └── useChapterVisuals.js   # Auto-viz DISABLED (Task 6 paused)
│   └── store/               # Zustand stores (reader, book, ui, annotations)
├── ROADMAP.md
├── ISSUES_LOG.md
├── NEXT_SESSION_PROMPT.md   # ← this file
├── pagemind.db
└── storage/                 # Local PDF and generated image storage
```

---

## 🌐 6. Important Network & Device Context
- **Development Environment:** Windows OS, Node.js + Python 3.12.
- **Dev Servers:** `python -m uvicorn main:app --reload --port 8000` (backend) and `npm run dev` (frontend, `http://localhost:5173`).
- **Network / DNS:** Mobile tethering (Samsung USB) has known carrier DNS blocks on `huggingface.co`. The verified working image engine is **Pollinations FLUX** (`https://image.pollinations.ai/prompt/...`) and **Dezgo**.
- **Build Status:** Frontend builds cleanly (`npm run build` with 0 errors). All 11 backend tests pass. Latest commit: `f3410ff` on `SamTal567/PageMind` GitHub.
