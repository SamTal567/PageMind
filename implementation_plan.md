# PageMind AI Features Technical Implementation Plan

This document details the exact technical architecture, data flows, library choices, backend schemas, and UI components for implementing all AI features in PageMind.

---

## 🎯 Architecture Goals & Budget Optimization

1. **Model-Agnostic Core**: All AI features will interface exclusively via `ai_provider.registry.get_provider()`, allowing runtime switching between **Gemini (Google)**, **OpenAI / OpenRouter**, and **Local Ollama** models.
2. **Token Efficiency**: 
   - Strict input truncation (~100–300 tokens per call).
   - Heavy local caching in SQLite (`ai_cache`, `word_cards`, `chapter_visuals`) so repeat requests cost 0 tokens.
3. **Lightweight Native Python Workflows (vs LangGraph)**:
   - Rather than pulling in heavy external agent frameworks like `langgraph` or `langchain` (which introduce complex dependency chains, latency overhead, and uncontrollable token-draining retry loops), we implement clean, **native Python async state pipelines** (`asyncio` + `TypedDict`).
   - This gives us multi-step agent workflows (e.g. Chapter Analysis $\rightarrow$ Visual Scene Selection $\rightarrow$ Image Generation $\rightarrow$ Caching) with zero bloat and 100% compatibility with our custom `BaseAIProvider`.
4. **No Heavy External Infrastructure**: Vector similarity search runs locally in SQLite via `sqlite-vec`. Flashcard scheduling runs on the client via `ts-fsrs`.

---

## 🔄 Native Python Agent Workflow Pipelines Architecture

To ensure predictability, fast execution, and zero bloat, all multi-step AI features use a stateful async pipeline pattern defined in `backend/agent_workflows.py`.

### 1. Scene Visualizer Pipeline Flow
```
┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐
│ Step 1: Text Extract &  │ ──> │ Step 2: LLM Art         │ ──> │ Step 3: Parallel Image  │
│ Paragraph Segmentation  │     │ Director Prompting      │     │ Gen (asyncio.gather)    │
└─────────────────────────┘     └─────────────────────────┘     └─────────────────────────┘
                                                                             │
                                                                             ▼
                                                                ┌─────────────────────────┐
                                                                │ Step 4: SQLite Caching  │
                                                                │ & URL Payload Return    │
                                                                └─────────────────────────┘
```
- **State TypedDict**:
  ```python
  class VisualizerWorkflowState(TypedDict):
      book_id: int
      chapter_id: int
      selected_passage: str | None
      para_hash: str
      art_prompt: str | None
      image_path: str | None
      status: str
  ```

### 2. RAG Retrieval & Synthesis Pipeline Flow
```
┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐
│ Step 1: Compute User    │ ──> │ Step 2: sqlite-vec      │ ──> │ Step 3: Context Payload │
│ Question Embedding      │     │ Cosine Search (Top 5)   │     │ Packaging & LLM Stream  │
└─────────────────────────┘     └─────────────────────────┘     └─────────────────────────┘
```
- **State TypedDict**:
  ```python
  class RAGWorkflowState(TypedDict):
      book_id: int
      session_id: str
      user_message: str
      query_vector: list[float]
      retrieved_chunks: list[dict]
      llm_response: str
  ```

### 3. Word Definition & Cache Workflow Pipeline
```
┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐
│ Step 1: Check ai_cache  │ ──> │ Step 2: Direct Context  │ ──> │ Step 3: Insert DB Card  │
│ (MD5 Word Hash)        │     │ Generation (JSON)       │     │ & FSRS Init State       │
└─────────────────────────┘     └─────────────────────────┘     └─────────────────────────┘
```

---

## 🧩 Detailed Feature Specifications

### 1. AI Word Deck & `ts-fsrs` Spaced Repetition (Task 5)

#### **Overview**
When a user highlights a word with the 🟢 **Green (Vocab)** highlighter:
1. The frontend requests contextual definition and usage examples from the backend.
2. The backend generates JSON definitions and saves the word to SQLite.
3. The frontend displays an interactive flashcard deck utilizing the **`ts-fsrs`** library for scientifically optimal spaced repetition scheduling (`Again`, `Hard`, `Good`, `Easy`).

#### **Data Schemas & Database Updates (`backend/db.py`)**
Extend `word_cards` table to store FSRS memory state fields:
```sql
ALTER TABLE word_cards ADD COLUMN due TIMESTAMP;
ALTER TABLE word_cards ADD COLUMN stability REAL DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN difficulty REAL DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN elapsed_days INTEGER DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN scheduled_days INTEGER DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN reps INTEGER DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN lapses INTEGER DEFAULT 0;
ALTER TABLE word_cards ADD COLUMN state INTEGER DEFAULT 0; -- 0=New, 1=Learning, 2=Review, 3=Relearning
```

#### **Backend Endpoints (`POST /word/define`)**
- Input: `{ "book_id": int, "chapter_id": int, "word": str, "sentence": str }`
- Logic:
  1. Check `ai_cache` for `key = MD5(f"word_{word.lower()}")`.
  2. If missing, query `provider.generate_json()` with strict prompt:
     ```json
     {
       "word": "string",
       "part_of_speech": "noun|verb|adjective|...",
       "definition": "concise context-aware definition",
       "examples": ["example sentence 1", "example sentence 2"]
     }
     ```
  3. Save to `word_cards` with initial FSRS default parameters.

#### **Frontend Implementation (`frontend/src/components/WordDeck`)**
- Install npm package: `npm install ts-fsrs`
- On Card Review:
  - User flips card to see definition.
  - Buttons: `Again` (1), `Hard` (2), `Good` (3), `Easy` (4).
  - Calling `fsrs().repeat(card, now)` calculates new `due` timestamp and updates card state via API `PATCH /words/{card_id}/fsrs`.

---

### 2. AI Scene Visualizer & Inline Illustrations (Task 6)

#### **What the End Result Looks & Feels Like for the Reader**
- **In-Page Experience**: Imagine reading a novel, and as you scroll, a beautiful custom-generated illustration appears cleanly nestled between paragraphs—just like a classic illustrated hardcover novel or a digital magazine layout.
- **Two Ways to Use It**:
  1. **Manual Selection (Pink Highlight)**: Select any vivid text (a character description, an action sequence, a scenery shot) using the 🌸 **Pink** highlighter $\rightarrow$ click **"Visualize Scene"** $\rightarrow$ an illustration generates right beneath that paragraph.
  2. **Auto-Suggest Chapter Visuals**: Click the **"Suggest Visuals"** button at the top of a chapter $\rightarrow$ AI picks the 2–3 most visually striking scenes in the chapter and generates inline illustrations automatically.
- **Full-Screen Lightbox**: Clicking any inline illustration opens a cinematic full-screen lightbox modal displaying the high-res artwork, the prompt used, and the matching excerpt from the book.
- **Caching**: Once generated, images are stored on local disk and linked in SQLite—re-opening the book loads the art instantly with 0 API tokens.

#### **Architecture & Data Flow**
1. **Prompt Expansion**: LLM turns paragraph text into cinematic image prompt.
   - System Instruction: *"You are a movie art director. Translate the passage into a detailed, style-consistent art prompt focusing on lighting, composition, camera angle, and subject."*
2. **Image Generation**: `provider.generate_image(prompt, output_path)` outputs `.jpg` image stored in `backend/storage/images/{book_id}/{para_hash}.jpg`.
3. **UI Placement**: Visuals are mapped by `para_hash` / `para_index` and rendered in `InlineVisual.jsx` directly beneath target paragraphs.

---

### 3. Slang & Idioms Scanner (Task 7)

#### **What the End Result Looks & Feels Like for the Reader**
- **The Problem It Solves**: When reading fantasy (*Dune*, *Wheel of Time*), historical fiction (*Shakespeare*, Victorian novels), or sci-fi, books are full of obscure idioms, regional slang, or fictional in-universe terminology.
- **In-Page Experience**:
  - In the reader top bar, you click **"Scan Slang & Idioms"**.
  - A sleek, Instagram-story style floating card popover slides up over your reader.
  - You can swipe left/right through 4–6 detected terms for that chapter.
  - **Card Layout**:
    - 🏷️ **Phrase**: *"Curtain-lecture"* or *"Gom Jabbar"*
    - 📖 **Excerpt from Book**: *"She delivered a stern curtain-lecture before turning away."*
    - 💡 **Literal Meaning**: *"A lecture delivered behind a window curtain."*
    - 🎯 **Actual / In-Universe Meaning**: *"A private scolding given by a wife to her husband in bed."*
- **Why it's awesome**: Readers get a 10-second instant cheat sheet for complex vocabulary without breaking reading flow or opening Google in another tab.

#### **Backend Endpoint (`POST /slang/scan`)**
- Receives chapter text payload.
- Returns JSON array of detected slang, idioms, and archaic terms with literal vs contextual definitions.

---

### 4. AI Chapter Quiz Generator (Task 8)

#### **Overview**
Generates 5-question comprehension and vocabulary quizzes per chapter to reinforce reading retention.

#### **Backend Endpoint (`POST /quiz/generate`)**
- Combines chapter text summary + green vocabulary words learned in that chapter.
- Prompts LLM to produce JSON:
  ```json
  {
    "questions": [
      {
        "id": 1,
        "question": "What primary motivation drove the protagonist to enter the vault?",
        "options": ["Option A", "Option B", "Option C", "Option D"],
        "answer": "Option B",
        "explanation": "Chapter text states..."
      }
    ]
  }
  ```

#### **Frontend UI**
- Modal quiz flow inside `WordDeck/index.jsx` with real-time feedback (green highlight for correct, red shake for incorrect, accuracy summary at end).

---

### 5. Lightweight Local RAG Chatbot Sidebar (`sqlite-vec`) (Task 10)

#### **Overview**
A conversational reading assistant in a collapsible right sidebar that can accurately answer questions about the book without exceeding context limits.

#### **Vector Storage Architecture (`sqlite-vec`)**
1. **Virtual Table Setup (`backend/db.py`)**:
   ```sql
   CREATE VIRTUAL TABLE IF NOT EXISTS docs_vec USING vec0(
     para_hash TEXT PRIMARY KEY,
     embedding float[768]
   );
   ```
2. **Ingestion / Embedding**:
   - During PDF upload or background indexing, `provider.generate_embedding(paragraph_text)` generates vectors stored in `docs_vec`.
3. **Similarity Search (`backend/rag.py`)**:
   - When user asks a question in `/chat`:
   - Query embedding is computed.
   - Vector similarity query retrieves top 3–5 matching paragraph hashes:
     ```sql
     SELECT para_hash, distance 
     FROM docs_vec 
     WHERE embedding MATCH ? 
     ORDER BY distance LIMIT 5;
     ```
   - Retrieved paragraph texts are injected into system prompt context payload.

---

## 🛠️ Summary of Proposed Code Changes

### Component 1: AI Provider Layer Integration
- **[MODIFY] [backend/main.py](file:///c:/Users/ASUS/Desktop/PageMind/backend/main.py)**: Update `/word/define`, `/visualize`, `/quiz/generate`, `/slang/scan`, and `/chat` to call `get_provider()` dynamically instead of hardcoded `gemini.py`.

### Component 2: Database Schema & RAG
- **[MODIFY] [backend/db.py](file:///c:/Users/ASUS/Desktop/PageMind/backend/db.py)**: Add FSRS columns to `word_cards` table and initialize `sqlite-vec` `docs_vec` table.
- **[NEW] [backend/rag.py](file:///c:/Users/ASUS/Desktop/PageMind/backend/rag.py)**: Implement `search_vector_chunks(db, query_text)` helper.

### Component 3: Frontend Spaced Repetition (FSRS)
- **[MODIFY] [frontend/package.json](file:///c:/Users/ASUS/Desktop/PageMind/frontend/package.json)**: Add `ts-fsrs` dependency.
- **[MODIFY] [frontend/src/components/WordDeck/index.jsx](file:///c:/Users/ASUS/Desktop/PageMind/frontend/src/components/WordDeck/index.jsx)**: Add `Again`, `Hard`, `Good`, `Easy` review buttons and FSRS scheduler integration.

---

## 🧪 Verification & Testing Plan

### Automated / API Verification
1. **Word Definition Test**: Send `POST /word/define` with sample sentence; verify JSON schema and check `ai_cache` table.
2. **FSRS Scheduling Test**: Verify `ts-fsrs` calculates next review intervals accurately in frontend console.
3. **`sqlite-vec` Query Test**: Run vector search query on sample PDF embeddings in SQLite to confirm distance ranking works cleanly.

### Manual Verification
1. **Highlight-to-Card Flow**: Highlight green word in reader $\rightarrow$ verify instant card creation in Word Deck.
2. **Quiz Flow**: Click "Quiz Me" in Word Deck $\rightarrow$ complete 5 questions $\rightarrow$ verify score summary.
3. **Chatbot Flow**: Ask question in Chatbot sidebar $\rightarrow$ verify response quotes relevant book paragraphs.
