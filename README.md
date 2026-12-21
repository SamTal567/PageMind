# PageMind

**A reading companion for putting language into practice.** Read PDFs and EPUBs, save useful phrases, rehearse conversations and check recall. PageMind includes a structured reader, an original PDF view, annotations and RSVP speed reading.

## Working with an AI agent

Start at [AGENTS.md](AGENTS.md). Run `python scripts/agent.py context` for a live checkout summary, the handoff and a guide to the code. For tools without repository instructions, use `python scripts/agent.py context --portable` and share the reviewed output as the opening prompt. Keep private content out of shared prompts.

Use `python scripts/agent.py check` to find stale links or routes and `python scripts/agent.py test all` to run the project checks. See [setup](docs/agent-map.md#setup) for focused tests and an isolated API.

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Node.js | 20+ | [nodejs.org](https://nodejs.org) |
| Python | 3.11+ | [python.org](https://python.org) |

---

## Setup

```bash
# 1. Clone
git clone <repo-url> pagemind
cd pagemind

# 2. Frontend dependencies
npm --prefix frontend ci

# 3. Backend dependencies
python -m venv .venv
source .venv/bin/activate  # PowerShell uses .\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt pytest

# 4. Optional provider configuration is documented in docs/reader-tools.md.
# Local import and reading require no API keys.
```

---

## Running in development

**Terminal 1 — Backend**
```bash
cd backend
python -m uvicorn main:app --reload
# API runs at http://localhost:8000
# Docs at  http://localhost:8000/docs
```

**Terminal 2 — Frontend**
```bash
cd frontend
npm run dev
# App runs at http://localhost:5173
```

Open [http://localhost:5173](http://localhost:5173) and upload a PDF or [DRM-free EPUB](docs/reader-tools.md#epub-import) to get started.

---

## Feature overview

| Feature | Description |
|---------|-------------|
| **PDF Reader** | Page-accurate rendering via react-pdf, three themes, adjustable font size |
| **RSVP Mode** | Full-screen word-flash reader, 100–800 WPM, ORP-anchored, persisted speed |
| **3-Color Highlights** | Yellow = quote, Green = word deck, Pink = visualize |
| **Illustrate** | Optional fal integration for selected passages, disabled by default |
| **Word Deck** | Green-highlight a word → AI definition, flip-card quiz, spaced repetition |
| **Chapter Quiz** | AI-generated 5-7 questions per chapter (MCQ, fill-in-the-blank, context) |
| **Slang Scanner** | Auto-detects slang/idioms per chapter with real-life usage examples |
| **Paragraph Annotations** | Right-click any paragraph → typed note + emoji reactions |
| **AI Chatbot** | Floating sidebar, knows your book, highlights, notes, and word deck |
| **Character Gallery** | Auto-populates as you visualize named characters and places |
| **EPUB Import** | Read reflowable EPUB 2 and 3 books with chapter navigation and embedded images |
| **Communication practice** | Coach, audio, phrase practice and Lab role-play |

---

## Original build plan

These phases record early proposals. See [reader tools](docs/reader-tools.md) for implemented workflows and current limits.

| Phase | Name | Deliverables |
|-------|------|-------------|
| 0 | Working reader | PDF upload, chapter detection, reader view, 3 themes, RSVP |
| 1 | Highlights + annotations | 3-color highlights, paragraph notes, emoji reactions |
| 2 | Vocabulary system | Word deck, flip-card quiz, AI definitions, slang scanner, chapter quiz |
| 3 | Visualization | Gemini prompt engine, Imagen 3, inline images, character gallery |
| 4 | Chatbot | Floating sidebar, Gemini chat, book context injection, Notion + GCal |
| 5 | Book intelligence | Google Books metadata, author search, reading streaks |
| 6 | Tauri + PWA | Desktop build, Android PWA, offline support |

---

## Tech stack

- **Frontend**: React 18 + Vite + Zustand + react-pdf + axios
- **Backend**: FastAPI + PyMuPDF + aiosqlite + python-multipart
- **AI**: See [providers and settings](docs/reader-tools.md#local-configuration)
- **Styling**: CSS variables + CSS Modules (no Tailwind)
- **Storage**: SQLite (data) + filesystem (PDFs, images, EPUBs)
- **Desktop** *(later)*: Tauri (Rust shell, same React frontend)
- **Mobile**: PWA install

---

*Built with the PageMind concept by Sam (Samarth Talreja)*
