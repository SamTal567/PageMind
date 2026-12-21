# PageMind roadmap

## Current handoff

New agents should start with [AGENTS.md](AGENTS.md) and [the latest handoff](NEXT_SESSION_PROMPT.md). Run `python scripts/agent.py context` for the live checkout and [code map](docs/agent-map.md). The original plan below records older decisions. Its provider, budget and test counts are historical.

- [x] Add shared agent instructions, a compact handoff, focused context reports, reference checks and an isolated test runner.
- [x] Import reflowable EPUB 2 and 3 alongside PDF using the structured reader. The former Calibre export path remains retired.
- [x] Connect Save phrase to a local Practice queue with context clues, usage examples, self-assessment, scheduled review and Markdown export.
- [x] Restore PDF page and reading mode, disambiguate repeated Find matches, improve chapter progress and add a connected Chrome workflow.

## Next priorities

1. **Protect practice history.** Add a versioned backup and restore format for phrases, examples and review dates. Test merging two devices, duplicates and corrupt imports without replacing the existing deck. Markdown export is currently for reading.
2. **Keep annotations attached to the right sentence.** Add occurrence information to note and highlight anchors. Test identical paragraphs in one chapter and across chapters before and after reparse. Show ambiguous legacy matches for review.
3. **Measure import fidelity.** Compare authorized sample books with expected chapter order, captions, lists and footnotes. Prioritize multi-column PDF reading order, scanned pages and EPUB files with multiple chapters in one document. Offer a preview before replacing content.
4. **Test communication outcomes.** Try short speaking prompts with delayed recall. Compare unaided sentence production with self-reported usage. Check provider cost and answer quality on approved excerpts before enabling any paid automation.
5. **Prepare for broader use.** Verify gesture handling, audio permissions and reduced motion on physical phones. Test offline availability and data recovery before offering installation. Keep network access local pending authentication and per-user data separation.

## Original strategy and resources

PageMind is a **100% Native PDF-First AI Reading Companion**. 

To accelerate development, we are leveraging existing high-quality open-source GitHub projects and maximizing the **GitHub Student Developer Pack** and your **$5 OpenAI API credit**.

### 🔧 Open-Source GitHub Tooling Integration
Rather than reinventing the wheel, we will use these proven open-source libraries:
1. **Lightweight RAG (Backend)**: Instead of heavy vector databases, we will use [**`sqlite-vec`**](https://github.com/asg017/sqlite-vec), a blazing-fast, single-file C extension for SQLite. It replaces the deprecated `sqlite-vss` and allows us to store paragraph embeddings and perform vector similarity search natively in SQLite.
2. **Spaced Repetition Algorithm (Frontend)**: For the Word Deck flashcards, we will integrate [**`FSRS.js`**](https://github.com/open-spaced-repetition/fsrs.js) (Free Spaced Repetition Scheduler). It is the modern standard (outperforming Anki's SM-2) and easily integrates into React.
3. **RSVP Speed Reader (Frontend)**: We can adapt or draw heavy inspiration from components like `react-speed-reader` (Radivarig) or `rsvp-speed-reader` (snowfluke) to handle Optimal Recognition Point (ORP) highlighting and stream timing.

### 🎓 Developer Resources Optimization
- **GitHub Student Developer Pack**: Provides **200 monthly AI Credits** via GitHub Copilot (useful for auto-completing our React/FastAPI code during development). We can also utilize free tier access to Notion (Notion Education Plus Plan) for the annotation exporting feature.
- **$5 OpenAI Credit**: Perfect for generating text embeddings (via `text-embedding-3-small` which is extremely cheap) for `sqlite-vec`, and powering the Chatbot/Quiz generation using `gpt-4o-mini` while staying well under budget.

---

## Architecture snapshot from August 2026

### 🏗️ Architecture
- **Backend**: FastAPI (Python 3.12+). We use PyMuPDF (`fitz`) to parse PDFs into chapters and paragraphs, hashing paragraphs (`para_hash`) for robust anchoring. SQLite is used for storage.
- **Frontend**: React (Vite) + CSS Modules. We have implemented a premium, editorial digital magazine aesthetic using `Cormorant Garamond` and `Plus Jakarta Sans`, complete with glassmorphism and CSS animations. State is managed via Zustand.

### ✅ What is Working
- **Library & Uploads**: Users can upload PDFs. The backend parses them using a 3-tier cascade parser with page caching, bounding-box heading detection, extracts chapters/paragraphs, and saves them to SQLite. The Library page features a massive, cinematic "Continue Reading" hero component, plus metadata edit capabilities (book title & author editing).
- **Reader Engine**: Reflow Reader with virtualized scrolling (`@tanstack/react-virtual`), restoring scroll position smoothly with bookmark tracking and debounced scroll listeners.
- **RSVP Speed Reader**: Speed reading overlay with standard Spritz ORP alignment, tap-to-play/pause, and punctuation-aware rhythm delays.
- **Highlighting & Annotations**: 3-color contextual menu (Quote, Vocab, Visualize) with viewport edge clamping, deterministic hash fallbacks, multi-color nested span preservation, full deletion support, and unified centered Annotate modal popup with emoji reactions (`💭 🔥 ❤️ ⭐ 🤔`) and notes.
- **Task 5 (AI Word Deck & `ts-fsrs` Spaced Repetition)**: Operational with live contextual definitions, deduplication across chapters, 3D flip card layout, "All" vs "Due Now" study filter tabs, individual card deletion, and `ts-fsrs` memory rating buttons (`Again`, `Hard`, `Good`, `Easy`).
- **Task 6 (AI Scene Visualizer)**: Multi-engine image generation pipeline (DALL-E 3 -> Pollinations -> Unsplash fallback -> SVG), inline canvas rendering with `🎨 Key Scene` badges and Lightbox.
- **Task 7 (Slang & Idioms Scanner)**: `POST /slang/scan` API cached in SQLite `ai_cache` with full 14k character chapter context window + Instagram-story style popover card deck (`🔥 Slang`) with touch swipe navigation.
- **Task 8 (AI Chapter Quiz Generator)**: `POST /quiz/generate` & `POST /quiz/submit` with 14k chapter context, historical quiz attempts tracking (`GET /books/{id}/chapters/{id}/quiz-results`), and step-by-step quiz popover (`📝 Quiz`) with accuracy scoring and confetti.
- **Task 9 (Character & World Wiki Gallery)**: `GET /books/{id}/gallery` & `POST /gallery/generate-bio` + trading-card Wiki grid (`🌐 Wiki`) with entity category filter tabs (`All`, `Characters`, `Locations`, `World Lore`), image error fallback, and local file cleanup on deletion.
- **Task 10 (RAG Chatbot Companion & Session Memory)**: `sqlite-vec` vector similarity search across paragraph embeddings using `text-embedding-3-small` + active chapter context anchors + formatted markdown rendering in resizable chatbot sidebar (`💬 Chat`) with multi-session memory and `+ New Chat` reset button.

### 🚀 Immediate Next Priorities
1. **Production Security & Deployment (Task 11)**: Audit CORS, dynamic `VITE_API_URL`, error handling, and deploy to staging.
2. **PWA & Offline Reading (Task 11)**: Add Service Worker, `manifest.json`, and offline SQLite sync.
3. **Anki / Notion / Obsidian Export**: Add export options for Word Deck vocabulary to Anki `.apkg` and reading notes to Notion/Obsidian.


---

## ⚡ Token-Saving Architecture & Lightweight Local RAG

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       Uploaded Book PDF (300 Pages)                         │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ PyMuPDF Parser
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│          SQLite `sqlite-vec` Chunks (Indexed by Chapter & `para_hash`)      │
└──────────────────┬──────────────────────────────────────┬───────────────────┘
                   │                                      │
                   ▼                                      ▼
        [1. Direct Selective Context]               [2. Lightweight Local RAG]
  • Visualizer: 1 paragraph (~150 tokens)     • Chatbot queries retrieve top 3-5
  • Word Deck: 1 sentence (~100 tokens)        chunks via semantic vector search
                   │                                      │
                   └──────────────────┬───────────────────┘
                                      │
                                      ▼
                        [3. Local Caching Layer]
  • Pre-computed DB results for words, quizzes, visual prompts, & slang cards
  • 2nd query for same word/chapter = 0 API tokens!
```

---

## 📋 Sequential Feature-by-Feature To-Do List

### Task 1: Core Clean-up & Backend PDF Engine Refactoring
- [x] **Subtask 1.1: Delete EPUB Dependencies**
  - [x] Delete `backend/epub.py`, remove `EPUBS_DIR` routing, and strip `calibre`/`ebooklib` requirements.
- [x] **Subtask 1.2: Refactor PDF Chapter Extraction (backend/parser.py)**
  - [x] Implement **3-Tier Cascade Parsing Engine** (TOC Bookmarks -> Font Heuristics -> 15-Page Fallback Chunking) for 100% text extraction guarantee.
  - [x] Implement `_merge_drop_caps()` pre-pass to merge single drop-cap letters (e.g. "D", "T") into body text.
  - [x] Strengthen `_is_chapter_heading()` to reject single-word ALL-CAPS POV headers (GLYNDON, KILLIAN).
  - [x] Group extracted text lines into clean paragraph blocks separated by `\n\n`.
  - [x] **New Improvements**: Global body font size, header/footer stripping, multi-line title merging, TOC filtering, Unicode normalization, centered text detection, and scene break image detection.
  - [x] Filter hierarchical PDF bookmarks to the real numbered-chapter level while preserving pre-chapter text as a single **Front Matter** section.
  - [x] Add `POST /admin/reparse/{book_id}` endpoint. *(already existed)*
- [x] **Subtask 1.3: Paragraph Hash Anchor System**
  - [x] Implement `para_hash = MD5(text[:80])[:8]` in `parser.py`.
  - [x] Add `extract_paragraphs()` function to split chapter text into hashed chunks.
  - [x] Add `paragraphs` table and `ai_cache` table to SQLite schema in `db.py`.
- [x] **Subtask 1.4: Native PDF Images & Table Rendering**
  - [x] Extract meaningful embedded images and faithful 2x table crops with deterministic hashing, filtering, and safe paths.
  - [x] Anchor extracted media to chapters without changing chapter text, paragraph hashes, or text-only parsing behavior.
  - [x] Persist extracted media with validated filesystem finalization/cleanup helpers and isolated SQLite test coverage.
  - [x] Expose ordered mixed content blocks and render them in the virtualized reader without scroll jumps.
  - [x] Complete end-to-end automated and visual verification.
  - [x] Preserve structured PDF headings, paragraphs, lists, definitions, quotations, code, and scene breaks for new uploads while retaining legacy parser output and stored word counts.
  - Structured-content verification (September 4, 2026): Python 3.12.10 backend suite `92 passed, 1 warning`; frontend test suite `23 passed`; deterministic Chrome fixture passed exact `390x844` and `820x1180` shells, contained long-code scrolling (356/817 and 518/817), visible list markers (`disc`), and grouped-list child progress across two reloads; Vite production build transformed `211 modules` with zero errors. An isolated `/books/upload` produced 12 sections, 85,787 stored words, the required Chapter 1 level-2/level-3 headings and `Speed optimized` definition, one consecutive four-item unordered list across source pages 39-40, and 16 ordered media rows; the read-only live book 6 snapshot remained identical before and after. Real Chrome manual visual review verified on phone (`390x844`) and tablet (`820x1180`): chapter selection persistence across reload (`cbd2456`), semantic headings, inline media ordering without horizontal overflow, definition terms/descriptions (`dl`/`dt`/`dd`), horizontal code scrolling (`overflow-x: auto`), and annotation popup controls.
  - Out of scope: OCR and semantic HTML table reconstruction.

---

### Task 2: Provider-Agnostic AI Abstraction Layer & `sqlite-vec` Setup
- [x] **Subtask 2.1: Abstract AI Provider Framework (`backend/ai_provider/`)**
  - [x] Build `BaseAIProvider` class (`generate_text()`, `generate_json()`, `generate_image()`, `generate_embedding()`).
  - [x] Implement **Gemini Adapter** (`gemini_provider.py`) wrapping google-genai SDK.
  - [x] Implement **OpenAI-Compatible Adapter** (`openai_provider.py`) supporting OpenAI, OpenRouter, and Ollama via httpx.
  - [x] Implement **Provider Registry** (`registry.py`) with runtime switching and auto-detection.
  - [x] Add `GET/POST /settings/ai` endpoints for provider switching.
- [x] **Subtask 2.2: SQLite AI Cache & Vector Extension**
  - [x] `pip install sqlite-vec` and load extension in `db.py`.
  - [x] Create `docs_vec` virtual table for RAG paragraph embeddings.
  - [x] Create `ai_cache` table for caching generated quizzes, prompts, and words.

---

### Task 3: Reader Engine Optimization & RSVP Integration
- [x] **Subtask 3.1: Reader Engine Consolidation (frontend/src/components/Reader)**
  - [x] Deprecated and deleted the legacy `react-pdf` Canvas viewer to optimize performance and prevent memory lag.
  - [x] UI now defaults purely to Reflow View which powers all core AI interactions.
- [x] **Subtask 3.2: Typography & Theme Engine**
  - [x] Lora serif font, Paper White/Sepia/Dark themes, font size scaling (`A-` / `A+`).
- [x] **Subtask 3.3: RSVP Speed-Reader Overlay**
  - [x] Integrate/adapt open-source React RSVP logic (ORP highlighting, 100–800 WPM slider).
- [x] **Subtask 3.4: Premium UX/UI Redesign (Editorial Aesthetic)**
  - [x] Update typography to use Cormorant Garamond and Plus Jakarta Sans.
  - [x] Implement a cinematic "Hero" component for the Library's Continue Reading section.
  - [x] Add glassmorphism floating pill footer with instant font controls, RSVP speed reader, and reading metrics.

---

### Task 4: 3-Color Highlight & Paragraph Annotations
- [x] **Subtask 4.1: 3-Color Contextual Selection Menu**
  - [x] Floating menu: 🟡 **Yellow** (Quote), 🟢 **Green** (Vocab), 🌸 **Pink** (Visualize).
  - [x] Connect selection to backend `POST /highlights` anchored by `para_hash`.
  - [x] Viewport boundary clamping ensuring menus never render offscreen + deterministic selection hashing.
  - [x] Full highlight deletion support (`DELETE /books/{book_id}/highlights/{highlight_id}`).
- [x] **Subtask 4.2: Paragraph Annotation & Context-Rich Modal**
  - [x] Redesigned Annotation modal with passage context snippet preview (`Cormorant Garamond`), curated emoji reaction tray (`💭 🔥 ❤️ ⭐ 💡 🤔 😤 😂 🌟 📌`), 1-tap quick tags (`#insight`, `#favorite`, `#character`, `#theme`, `#question`), and 1-click delete/remove action.
  - [x] Luxury inline editorial margin callouts with theme accent border, emoji reaction row, and instant hover edit/delete controls.
- [x] **Subtask 4.3: Reading Notes & Annotations Journal Drawer**
  - [x] Full-fledged central reading journal drawer (`frontend/src/components/Annotations/Journal.jsx`) with live search across notes & quoted passages, emoji filter pills, chapter selectors, 1-click smooth jump to reader paragraph, and 1-click **Export to Markdown (`.md`)** & **Copy for Notion/Obsidian**.

---

### Task 5: AI Feature 1 — AI Word Deck & `ts-fsrs` Spaced Repetition
- [x] **Subtask 5.1: Contextual Definition API (`POST /word/define`)**
  - [x] Fetch highlighted word + target sentence (~100 tokens). Check SQLite cache.
  - [x] Deduplicate repeated word definitions across chapters to keep flashcard decks clean.
  - [x] Generate JSON: `{ word, part_of_speech, definition, book_sentence, example_1, example_2 }`.
- [x] **Subtask 5.2: Word Deck UI & Flip-Card Quiz**
  - [x] Interactive 3D Flip-Card UI with "All Words" vs "Due Now" study filter tabs and live counters.
  - [x] **Implement `FSRS.js`**: Integrated `ts-fsrs` algorithm with rating buttons (`Again`, `Hard`, `Good`, `Easy`) and database state persistence (`PATCH /words/{id}/fsrs`).
  - [x] Individual card deletion support (`DELETE /words/{id}`) with optimistic UI removal.

---

### Task 6: AI Feature 2 — AI Scene Visualizer *(Paused — Resume Later)*
- [x] **Subtask 6.1: Multi-Engine Visualization API (`POST /visualize` & `POST /auto-visualize`)** *(Feature paused for dedicated future enhancement)*
  - [x] Auto-generation in `useChapterVisuals.js` fully disabled — the hook now returns `{ visualMap: {}, generating: false }` immediately without making any API or DB calls.
  - [x] `<InlineVisual>` rendering block commented out in `frontend/src/components/Reader/ReaderContent.jsx`.
  - [x] **Bug Fixed**: Cached images stored in the DB were still loading and causing (1) stale images appearing in the reader and (2) chapter auto-scrolling to the bottom on open. Root cause was the `onLoad={() => virtualizer.measure()}` callback triggering TanStack Virtual re-measurement after async image load. Both issues resolved by fully disabling the hook and commenting out the render block.
  - [x] "Visualise" removed from active `HighlightMenu.jsx`.
- [x] **Subtask 6.2: Scene Visualizer UI & Lightbox** *(Paused — infrastructure intact)*

> ⏸️ **PAUSED**: To restore, uncomment the `getChapterVisuals` fetch in `useChapterVisuals.js` and the `<InlineVisual>` block in `ReaderContent.jsx`.

---

### Task 7: AI Feature 3 — Idioms, Slang & Cultural Expressions Coach (Upgraded)
- [x] **Subtask 7.1: Idioms & Real-World Communication API (`POST /slang/scan`)**
  - [x] Scans chapter excerpt (up to 14k chars) for 4 to 8 distinctive idioms, figures of speech, & cultural colloquialisms.
  - [x] Returns rich communication metadata: `tone_tag` (`💼 Workplace`, `🎭 Humorous`, `🏛️ Literary`, `💬 Casual`), `modern_equivalent` (plain modern everyday translation), `origin_story` (fascinating etymology/backstory), `best_use_case` (social etiquette & conversation tips), 2 realistic examples, and interactive `challenge` scenario. Cached under `slang_v2_ch_` in SQLite `ai_cache`.
- [x] **Subtask 7.2: Interactive Slang Deck UI with Micro-Challenges & FSRS Sync**
  - [x] Instagram-story-style popover deck with top clickable segmented progress bars, tone badges, side-by-side comparison (🛑 Literal vs 💡 Actual), modern translation card, and etymology backstory callout.
  - [x] **1-Click "➕ Add to Word Deck"**: Directly syncs any featured idiom into the `ts-fsrs` spaced repetition deck.
  - [x] **"🎯 Test Yourself" Micro-Challenge Tab**: Interactive multiple-choice scenario for each idiom with immediate validation and explanation.
  - [x] Touch swipe gestures (`onTouchStart`, `onTouchMove`, `onTouchEnd`) and keyboard navigation (`←`, `→`, `Space`, `Esc`).

---

### Task 8: AI Feature 4 — Vocabulary & Communication Quiz Engine (Upgraded)
- [x] **Subtask 8.1: Comprehensive Vocabulary & Communication API (`POST /quiz/generate` & `POST /quiz/submit`)**
  - [x] Generates **10 to 12 rich questions** across 5 pedagogical archetypes: `Word Nuance`, `Real-World Communication`, `Diction Upgrade`, `Natural Collocation`, and `Subtext & Rhetoric`.
  - [x] Returns `category` and `target_word` metadata for every question with practical speech/writing explanations, cached under `quiz_v2_...` in SQLite `ai_cache`.
  - [x] Persists user quiz attempt score & answers in SQLite `quiz_results` table.
- [x] **Subtask 8.2: Interactive Quiz UI with 1-Click Word Deck Integration (`frontend/src/components/Quiz/`)**
  - [x] Question map navigator pills showing progress and real-time status across 10–12 questions.
  - [x] Distinct category badges (`🎯 Word Nuance`, `💬 Communication`, `✨ Diction Upgrade`, `🧩 Collocation`, `🔍 Subtext & Rhetoric`).
  - [x] **1-Click "➕ Add to Word Deck" button**: Instantly save any target word encountered in the quiz directly into the FSRS Spaced Repetition deck.
  - [x] Comprehensive completion screen with target word review chips and score calculation.

---

### Task 9: AI Feature 5 — Character & World Wiki Gallery *(Paused — Resume Later)*
- [x] **Subtask 9.1: Entity Extraction & Bio Generator Backend (`GET /books/{id}/gallery`, `POST /gallery/generate-bio`, `POST /gallery/add`)**
  - [x] Auto-generate spoiler-safe character bios and portraits during character visualization, persisted in SQLite `gallery` table.
  - [x] Clean up local image files on disk when deleting entity cards (`DELETE /gallery/{entity_id}`).
  - [x] **`🌐 Wiki` button removed from reader toolbar** — feature paused alongside Task 6 (Scene Visualizer) since auto-population depends on the visualizer pipeline. All backend routes and the `Gallery` component are intact and ready to resume.
- [x] **Subtask 9.2: Visual Wiki Gallery UI (`frontend/src/components/Gallery/`)**
  - [x] Trading-card grid UI with entity category filter tabs (`All`, `Characters`, `Locations`, `World Lore`), high-res portraits, broken image placeholder fallbacks, expandable bio lore modal, and deletion controls.

> ⏸️ **PAUSED**: Wiki auto-population is coupled to the Scene Visualizer (Task 6). Both features will be resumed together in a dedicated future session. To restore, uncomment the `🌐 Wiki` button in `frontend/src/components/Reader/ReaderHeader.jsx` and re-enable auto-visualize in `useChapterVisuals.js`.

---

### Task 10: AI Feature 6 — RAG Chatbot Sidebar & Session Memory
- [x] **Subtask 10.1: Lightweight Local RAG Retriever & Batch Indexer (`backend/rag.py`)**
  - [x] Query `docs_vec` virtual table in SQLite via `sqlite-vec` to return top 3–5 semantically matching paragraphs.
  - [x] Concurrent batch vector embedding generator (20x faster) + automatic background indexing on PDF upload.
  - [x] Adaptive vector dimension normalizer (1536-dim schema matching across OpenAI & Gemini).
- [x] **Subtask 10.2: Chatbot API & Dynamic Session Memory (`POST /chat`)**
  - [x] Package `sqlite-vec` chunks + user notes + active reading chapter context anchor (`chapter_num`) into a prompt payload.
  - [x] Persistent session history stored in SQLite `chat_history` table with multi-session support and session deletion (`DELETE /books/{book_id}/chat/{session_id}`).
- [x] **Subtask 10.3: Resizable Chatbot Sidebar UI & Multi-Session Controls**
  - [x] Floating sidebar with quick action prompt buttons (*"Explain this chapter"*, *"Summarize key themes"*, *"Who are the main characters?"*).
  - [x] Multi-session memory management + **"+ New Chat"** session reset button with automatic background session history cleanup.
  - [x] Clean markdown message rendering with formatted paragraphs, bold text, and bullet lists.

---

### Task 11: Deployment Readiness & PWA
- [ ] **Subtask 11.1: Production Security**
  - [x] Generate server-side PDF filenames so uploaded filenames cannot traverse or overwrite paths outside book storage.
  - [ ] Audit CORS, `.env`, and implement centralized Axios error toasts.
- [ ] **Subtask 11.2: Mobile & PWA Optimization**
  - [ ] `manifest.json`, PWA icons, and service worker caching for offline reading.

---

## 🧪 Verification Plan
Each task will be verified independently. Token logs will be audited during tests to confirm maximum efficiency of the $5 OpenAI API budget and the `sqlite-vec` RAG implementation.
