# PageMind

**AI-powered reading companion for novels and motivational books.** PageMind enriches the reading experience with AI scene visualization, a vocabulary-building word deck, an intelligent chatbot that knows your book, and deep annotation tools — all wrapped in a beautiful, distraction-free reader with three themes (Light, Sepia, Dark) and RSVP speed-reading mode.

> PageMind is built for narrative and motivational prose. It is explicitly *not* designed for technical books, finance books, or reference material.

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Node.js | 20+ | [nodejs.org](https://nodejs.org) |
| Python | 3.11+ | [python.org](https://python.org) |
| Calibre | latest | For EPUB export — [calibre-ebook.com](https://calibre-ebook.com) |
| Google AI Studio key | — | Free at [aistudio.google.com](https://aistudio.google.com) |

---

## Setup

```bash
# 1. Clone
git clone <repo-url> pagemind
cd pagemind

# 2. Frontend dependencies
cd frontend && npm install && cd ..

# 3. Backend dependencies
cd backend && pip install -r requirements.txt && cd ..

# 4. Environment
cp .env.example .env
# Edit .env — fill in GEMINI_API_KEY (required)
```

---

## Running in development

**Terminal 1 — Backend**
```bash
cd backend
uvicorn main:app --reload
# API runs at http://localhost:8000
# Docs at  http://localhost:8000/docs
```

**Terminal 2 — Frontend**
```bash
cd frontend
npm run dev
# App runs at http://localhost:5173
```

Open [http://localhost:5173](http://localhost:5173) and upload a PDF to get started.

---

## Feature overview

| Feature | Description |
|---------|-------------|
| **PDF Reader** | Page-accurate rendering via react-pdf, three themes, adjustable font size |
| **RSVP Mode** | Full-screen word-flash reader, 100–800 WPM, ORP-anchored, persisted speed |
| **3-Color Highlights** | Yellow = quote, Green = word deck, Pink = visualize |
| **Scene Visualizer** | Pink-highlight any passage → Gemini Flash → Imagen 3 image, 4 modes |
| **Word Deck** | Green-highlight a word → AI definition, flip-card quiz, spaced repetition |
| **Chapter Quiz** | AI-generated 5-7 questions per chapter (MCQ, fill-in-the-blank, context) |
| **Slang Scanner** | Auto-detects slang/idioms per chapter with real-life usage examples |
| **Paragraph Annotations** | Right-click any paragraph → typed note + emoji reactions |
| **AI Chatbot** | Floating sidebar, knows your book, highlights, notes, and word deck |
| **Character Gallery** | Auto-populates as you visualize named characters and places |
| **EPUB Export** | Convert any uploaded PDF to clean EPUB via Calibre |
| **PWA** | Installs as an Android app directly from Chrome |

---

## Build phases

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
- **AI**: Google Generative AI SDK (`gemini-2.0-flash` + `imagen-3.0-generate-002`)
- **Styling**: CSS variables + CSS Modules (no Tailwind)
- **Storage**: SQLite (data) + filesystem (PDFs, images, EPUBs)
- **Desktop** *(later)*: Tauri (Rust shell, same React frontend)
- **Mobile**: PWA install

---

*Built with the PageMind concept by Sam (Samarth Talreja)*
