# PageMind — Next Session Prompt & Project Handoff (August 2026)

## 📌 Project Overview
**PageMind** is a **100% Native PDF-First AI Reading Companion** with an editorial digital magazine design (`Cormorant Garamond` & `Plus Jakarta Sans`).

- **Repository**: Private GitHub repo at `https://github.com/SamTal567/PageMind.git`
- **Backend Stack**: FastAPI (Python 3.12+), SQLite (`pagemind.db`), `sqlite-vec` (vector similarity search), PyMuPDF (`fitz`).
- **Frontend Stack**: React (Vite), Zustand state management, CSS Modules, `ts-fsrs` (spaced repetition flashcards).
- **AI Provider**: Configured with OpenAI as primary provider using `gpt-4o-mini` (text/JSON) and `text-embedding-3-small` (vectors).

---

## ✅ Completed Tasks & Current Working Features

### 1. Primary AI Provider Migration (OpenAI `gpt-4o-mini`)
- Provider registry (`backend/ai_provider/registry.py`) initializes `OpenAICompatibleProvider` with model `gpt-4o-mini`.
- Root `.env` contains the user's `OPENAI_API_KEY`.
- Backend (`backend/main.py`) locates and loads root `.env` automatically regardless of execution directory.

### 2. Task 5: AI Word Deck & `ts-fsrs` Spaced Repetition (COMPLETE)
- **Live AI Definitions**: `POST /word/define` generates contextual definitions, parts of speech, and 2 example usage sentences via OpenAI `gpt-4o-mini`.
- **Database Persistence & Upsert**: `backend/db.py` `insert_word_card()` checks if a word already exists in a book and updates it in-place to avoid duplicates.
- **Cache Validation**: Invalid or fallback dummy definitions starting with `"Definition for "` are automatically ignored and overwritten with real OpenAI responses.
- **Context Clamping**: Sentence input length is clamped to ~200 chars to avoid prompt token inflation.
- **3D Flip Cards & FSRS Rating Buttons**: `frontend/src/components/WordDeck/index.jsx` renders 3D flip-cards with FSRS rating buttons (`Again`, `Hard`, `Good`, `Easy`) sending reviews via `PATCH /words/{id}/fsrs`.
- **Scrollable Panel**: `WordDeck.module.css` features smooth vertical scrolling (`overflow-y: auto`, `padding-bottom: 6rem`).
- **Chatbot Toggle Fix**: Floating chatbot toggle hides automatically when Word Deck drawer is open to prevent UI overlap.

### 3. Task 10: RAG Chatbot & Vector Engine (BACKEND COMPLETE & WIRED)
- **`backend/rag.py` Engine**: 
  - `index_book_paragraphs()` generates vector embeddings using OpenAI `text-embedding-3-small` (1536 dim) and stores them in `docs_vec` virtual table in SQLite.
  - `search_vector_chunks()` performs C-native KNN vector similarity search (`sqlite-vec`) returning top 4 relevant paragraph chunks for any question.
- **`/chat` Endpoint (`backend/main.py`)**:
  - Automatically queries `rag.search_vector_chunks()`, constructs system prompt with retrieved book context, and calls `get_provider().chat()`.
  - Saves full conversation to `chat_history` database table.

---

### 🚀 Next Steps for Next Session

1. **Test RAG Chatbot UI**:
   - Open Chatbot drawer, send a question about the book, and verify multi-turn context responses.
   - Add quick action prompt chips (*"Explain this chapter"*, *"Summarize key themes"*, *"Who are the main characters?"*).

2. **Implement Task 6: AI Scene Visualizer**:
   - `POST /visualize` endpoint for generating artwork prompts and calling DALL-E 3 / Imagen 3.
   - Inline visual rendering beneath paragraphs with full-screen lightbox modal (`VisualizerResult.jsx`).

3. **Implement Task 7: Slang & Idioms Scanner**:
   - `POST /slang/scan` endpoint scanning chapter text for slang/idioms.
   - Instagram-story style swipeable card carousel at chapter end.

4. **Implement Task 8: AI Chapter Quiz Generator**:
   - `POST /quiz/generate` endpoint returning 5-7 questions JSON (Vocab MCQs, fill-in-the-blank).
   - Step-by-step quiz screen in Word Deck panel.

---

## ⚡ Next Session Quick Prompt

Copy and paste the following prompt when starting your new chat session:

```text
Hi! I am resuming development on PageMind (AI eBook reader). Please read NEXT_SESSION_PROMPT.md and ROADMAP.md to get complete context on the codebase. 

Current status:
1. OpenAI gpt-4o-mini is configured as our primary AI provider in .env.
2. Task 5 (AI Word Deck & ts-fsrs Spaced Repetition) is 100% complete and verified.
3. RAG engine (backend/rag.py + sqlite-vec + text-embedding-3-small) and /chat endpoint are fully implemented.

Let me know you are up to speed, and let's work on the next task on our roadmap!
```
