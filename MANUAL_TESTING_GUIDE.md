# 📖 PageMind — Manual Testing Guide (User Acceptance Test)

Welcome to the **PageMind Manual Testing Guide**! This document provides a step-by-step walkthrough for a non-technical end user or QA tester to test every feature of the PageMind AI Reading Companion platform.

---

## 🏁 1. Quick Start & Launching the Application

### Prerequisites
Ensure both backend and frontend servers are running on your computer.

1. **Start Backend Server**:
   Open a terminal in `backend/` and run:
   ```bash
   python -m uvicorn main:app --port 8000 --reload
   ```
   *(Backend active at `http://localhost:8000`)*

2. **Start Frontend Server**:
   Open a second terminal in `frontend/` and run:
   ```bash
   npm run dev
   ```
   *(Frontend active at `http://localhost:5173`)*

3. **Open Browser**:
   Navigate to [**http://localhost:5173**](http://localhost:5173) in Chrome, Edge, or Firefox.

---

## 🧪 Test Suites

---

### Test Suite 1: Library & Book Management

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-1.1** | Open Library homepage (`http://localhost:5173`) | Page loads with modern dark aesthetic, showing uploaded books and upload zone. | [ ] |
| **TC-1.2** | Drag & drop a PDF file into the upload zone (or click to browse) | Upload progress bar appears. Book is uploaded, parsed, and appears in the library grid. | [ ] |
| **TC-1.3** | Click **"Continue Reading"** on a book card | Opens Reader view for that book at Chapter 1 or last saved position. | [ ] |
| **TC-1.4** | Click the **Edit (✏️)** icon on a book card | Modal opens allowing editing of Book Title and Author. Saving updates the card instantly. | [ ] |

---

### Test Suite 2: Reader Engine & Customization Controls

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-2.1** | Scroll down through chapter text | Smooth reflow text rendering with clear paragraph spacing and drop-caps. | [ ] |
| **TC-2.2** | Click **`Aa`** (Display Settings) in top header | Settings drawer opens. | [ ] |
| **TC-2.3** | Toggle themes (**Paper White**, **Sepia**, **Dark**) | Reader canvas background and text color instantly change cleanly. | [ ] |
| **TC-2.4** | Click font scaling buttons (**`A-`** / **`A+`**) | Font size increases or decreases smoothly across all paragraphs. | [ ] |
| **TC-2.5** | Click the **Sidebar (☰)** button on top left | Chapter index sidebar slides out listing all chapters. Clicking Chapter 2 jumps directly to it. | [ ] |
| **TC-2.6** | Click the **Bookmark (🔖)** icon in header | Bookmark icon fills in yellow and saves current reading position. | [ ] |

---

### Test Suite 3: RSVP Speed Reader

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-3.1** | Click **"⚡ Speed Read"** in the bottom floating toolbar | Fullscreen glassmorphic RSVP Speed Reader overlay opens. | [ ] |
| **TC-3.2** | Press **Spacebar** or click **Play (▶)** | Words stream rapidly one word at a time with red focal letter (ORP) centered. | [ ] |
| **TC-3.3** | Drag the **WPM Slider** (100–800 WPM) | Word display speed speeds up or slows down dynamically. | [ ] |
| **TC-3.4** | Press **Escape** or click **Close (✕)** | Speed reader overlay closes and returns smoothly to reader. | [ ] |

---

### Test Suite 4: Highlighting, Vocabulary Deck (FSRS) & Annotations

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-4.1** | Highlight a sentence with mouse cursor | Floating 3-color action popup appears (**🟡 Quote**, **🟢 Vocab**, **🌸 Visualize**). | [ ] |
| **TC-4.2** | Click **🟡 Yellow** | Sentence is highlighted yellow and saved to SQLite database. | [ ] |
| **TC-4.3** | Highlight a word and click **🟢 Green (Vocab)** | Word is highlighted green and AI fetches definition + contextual usage. | [ ] |
| **TC-4.4** | Click **`Cards (🎴)`** icon in header (or press **`W`**) | **Word Deck** side panel opens displaying flashcards. | [ ] |
| **TC-4.5** | Click a flashcard | Card flips in 3D showing definition, pronunciation, and memory rating buttons (**Again**, **Hard**, **Good**, **Easy**). | [ ] |
| **TC-4.6** | Click an FSRS rating button (e.g. **`Good`**) | Card updates spaced-repetition memory schedule and advances to next card. | [ ] |
| **TC-4.7** | Click paragraph margin annotation icon | Annotation drawer opens allowing note typing + emoji reaction selection (`💭 🔥 ❤️ ⭐ 🤔`). | [ ] |

---

### Test Suite 5: AI Scene Visualizer

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-5.1** | Highlight a descriptive paragraph and click **🌸 Visualize** | Visualizer mode modal opens (`Scene`, `Character`, `Mood`, `Abstract`). | [ ] |
| **TC-5.2** | Select **`Scene`** mode and click **Generate** | AI Art Director synthesizes prompt and generates image. | [ ] |
| **TC-5.3** | Inspect paragraph in reader canvas | Artwork renders inline beneath the paragraph with a **`🎨 Key Scene`** badge. | [ ] |
| **TC-5.4** | Click on the rendered scene image | Fullscreen Lightbox opens displaying high-resolution image + art prompt details. | [ ] |

---

### Test Suite 6: Slang & Idioms Scanner (`🔥 Slang`)

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-6.1** | Click **`🔥 Slang`** button in bottom floating toolbar | **Slang Deck** popover opens and scans chapter text. | [ ] |
| **TC-6.2** | Flip through cards (click card sides or use Arrow keys) | Instagram-story segmented progress bar advances to next idiom. | [ ] |
| **TC-6.3** | Inspect card contents | Shows phrase, literal definition, actual slang meaning, and 2 example sentences. | [ ] |

---

### Test Suite 7: AI Chapter Quiz Generator (`📝 Quiz`)

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-7.1** | Click **`📝 Quiz`** button in bottom floating toolbar | **Chapter Quiz** popover opens with loading spinner while generating 5 questions. | [ ] |
| **TC-7.2** | Select an answer option and click **Confirm Answer** | Selected option turns **Green (✓)** if correct or **Red (✕)** if incorrect with explanation badge. | [ ] |
| **TC-7.3** | Complete all 5 questions | Final Score Summary screen displays total percentage score, confetti animation, and retry option. | [ ] |

---

### Test Suite 8: Character & World Wiki Gallery (`🌐 Wiki`)

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-8.1** | Click **`🌐 Wiki`** button in top header bar | **Character & World Wiki** modal popover opens. | [ ] |
| **TC-8.2** | Inspect Trading Card grid | Displays character cards with portraits, character category badges (`CHARACTER` / `WORLD`), title, and bio snippet. | [ ] |
| **TC-8.3** | Click a character card (e.g. **Killian Carson**) | Expanded detail view modal opens showing high-res portrait, full AI background bio, and `🗑️ Remove Card` button. | [ ] |
| **TC-8.4** | Click `🗑️ Remove Card` | Card is removed from gallery and database. | [ ] |

---

### Test Suite 9: RAG AI Chatbot Companion

| Test Case ID | Test Action | Expected Result | Pass / Fail |
| :--- | :--- | :--- | :---: |
| **TC-9.1** | Click **`💬 Chat`** button on right floating margin | **AI Reader Assistant** sidebar slides open. | [ ] |
| **TC-9.2** | Click quick prompt button **"Summarize this chapter"** | Assistant performs RAG context retrieval and generates concise structured chapter summary. | [ ] |
| **TC-9.3** | Type custom question: *"Who is the main character in this chapter?"* | Assistant replies with accurate answer grounded in chapter text. | [ ] |
| **TC-9.4** | Click **`+ New Chat`** button at top of sidebar | Chat history clears and new session ID is initialized. | [ ] |

---

## 🛠️ Troubleshooting Common Issues

1. **Images not loading (404 Error)**:
   - Ensure backend API server is running on `http://localhost:8000`. Images are served statically from `/storage/images/`.

2. **AI features slow or timing out**:
   - Check internet connection for OpenAI API calls (`gpt-4o-mini`).
   - If AI API keys are exhausted, backend automatically falls back to cached SQLite data or fast Pollinations/SVG rendering.

3. **Page styling looks wrong**:
   - Clear browser cache (`Ctrl + Shift + R` or `Cmd + Shift + R`) to ensure latest Vite CSS styles are loaded.

---

*Happy Reading with PageMind!* 📚✨
