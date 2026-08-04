You are a senior frontend engineer specialising in reading-app UX. Your goal is to
make PageMind visually indistinguishable from Google Play Books / Kindle — beautiful,
polished, and production-quality. Think every pixel, every transition, every font.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
STEP 0 — MANDATORY SETUP (do these before anything else)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. Read memory:
   C:\Users\ASUS\.claude\projects\c--Users-ASUS-Desktop-PageMind\memory\project_pagemind.md

2. Read every file listed in "Key files" at the bottom of this prompt.

3. Invoke the `frontend-design` skill via the Skill tool BEFORE writing any CSS or JSX.

4. Use WebSearch / WebFetch to research:
   - "Google Play Books reader UI 2024 screenshots"
   - "Kindle web reader typography CSS"
   - "Readwise Reader design system"
   - "best reading app UI design patterns"
   Collect real visual references to guide every design decision.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WHAT IS BUILT / WHAT IS BROKEN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WORKS:
✓ PDF upload → chapters stored in SQLite
✓ Chapter sidebar slides in with backdrop
✓ Chapter text loads and renders
✓ RSVP overlay opens and flashes words
✓ Word Deck panel opens
✓ Bottom pill toolbar (Library / Words / RSVP / A− / A+)
✓ Three themes: light / sepia / dark
✓ Chatbot sidebar renders

BROKEN / MISSING:
✗ Chapter list shows junk entries: "D", "T", "I", "B", "G",
  "GLYNDON", "KILLIAN" — these are drop-cap letters and
  POV headers, not chapters. Parser fix is in code but the
  existing DB needs re-seeding. More importantly the fix is
  still insufficient (see Task 1).
✗ Text rendering: every sentence is its own <p> → wall of
  double-spaced single lines instead of proper paragraphs.
✗ Drop-cap "D" in "Disasters" → parser eats the "D" as a
  chapter heading, leaving "isasters" in the text.
✗ Highlight menu exists but color clicks do nothing (no
  backend calls wired).
✗ No image generation UI / Visualizer feature.
✗ Chatbot sends no messages to backend.
✗ Word Deck loads nothing from backend (hardcoded []).
✗ No reading progress (%, time remaining, position).
✗ No font/display settings panel (Kindle "Aa" button).
✗ Toolbar uses cheap emoji icons (📚 ⚡).
✗ Library cover placeholder is a grey box with one letter.
✗ No "Continue Reading" section on library.
✗ Theme toggle uses emoji ☀📜🌙.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 1 — FIX CHAPTER PARSER (backend/parser.py)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Root cause: InDesign/Scrivener PDFs store decorative drop caps as
separate text frames. PyMuPDF extracts them as isolated 1-char
blocks with a large font-size, which fires the heading heuristic.

Fix strategy (two-step):

Step A — Block merging pass (add BEFORE the heading loop):
After collecting all (line_text, line_size) tuples for a page,
run a merge pass: if a line_text.strip() is exactly 1 character
and the NEXT line exists, prepend that character to the next
line's text and remove it from the list. This reconstructs
"D" + "isasters start on black nights." → "Disasters start on black nights."

Step B — Strengthen _is_chapter_heading() guards:
The font-size heuristic should ONLY fire when:
  - len(stripped) >= 3
  - stripped has at least 2 words OR matches _CHAPTER_RE/_ROMAN_RE
  - NOT (1 word AND all-uppercase) — POV headers like GLYNDON/KILLIAN
Keep the existing <= 2 char guard and single ALL-CAPS word guard.

Step C — Add reparse endpoint (backend/main.py):
POST /admin/reparse/{book_id}
  → re-runs extract_chapters() on the stored PDF path
  → deletes existing chapters rows for that book_id
  → inserts fresh chapter rows
  → returns { "chapters_found": N }
This avoids deleting the whole DB.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 2 — FIX TEXT RENDERING (Reader/index.jsx)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Current code splits on every \n, creating a <p> per sentence.
Replace with proper paragraph grouping:

  const paragraphs = chapterText
    .split(/\n{2,}/)               // blank line = paragraph break
    .map(p => p.replace(/\n/g, ' ').trim())
    .filter(Boolean)

Render each paragraph as a <p>. This is how Kindle/Google Books
render extracted PDF text — grouped blocks, not sentence-per-line.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 3 — LIBRARY PAGE (clone Google Play Books shelf)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Reference: Google Play Books library — cards ~160×240px,
cover image fills 80% of card, title + author below, subtle
progress bar at card bottom, smooth hover lift + shadow.

Header:
- Left-align "PageMind" wordmark (Cormorant Garamond, 28px, weight 300)
- Right side: theme toggle (icon button, no emoji) + upload CTA
- Sticky header with subtle blur backdrop on scroll

Upload button:
- Prominent, styled like a real button: "+ Add Book"
- Shows an animated progress ring (not just text) during upload
- On success, smoothly inserts new card into grid

"Continue Reading" strip (if any book has progress_chapter > 0):
- Horizontal scroll strip above the main grid
- Larger card format (landscape 280×180px)
- Shows chapter progress: "Chapter 5 of 18" + thin progress bar

Main grid:
- grid-template-columns: repeat(auto-fill, minmax(150px, 1fr))
- max-width: 1100px, centered
- gap: 1.5rem

Book card:
- Cover: 2/3 aspect ratio. If no cover_url → generate a
  gradient cover using the book title's first two colors
  (hash the title to pick from a curated palette of 8 warm
  gradient pairs, e.g. "#8B4513 → #C4976A", "#2C3E50 → #3498DB").
  Overlay the title in white Cormorant Garamond centered on
  the gradient. This is what Play Books does for books without covers.
- Hover: translateY(-4px), box-shadow upgrade, cover overlay
  shows a semi-transparent "Read" pill button centered
- Info section: title (2-line clamp, Lora 13px 600),
  author (Lora 12px muted), progress bar (if in progress):
  thin 2px bar at the very bottom of the card in accent color

Empty state:
- Large open book SVG illustration (inline, theme-colored)
- "Your library is empty" heading
- "Upload a PDF to begin your reading journey" subtext
- Prominent upload button below

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 4 — READER UI (clone Kindle / Google Play Books reader)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Research first: fetch screenshots/CSS of Kindle's reading chrome.
The golden rule: the text IS the UI. Everything else disappears.

Top bar (auto-hide behavior):
- Visible on load, fades to opacity 0 after 3s of no mouse
  movement/touch. Reappears on mouse move or tap.
- Left: hamburger to open chapter list
- Center: current CHAPTER title (not book title) in Cormorant
  Garamond, muted color, 15px — acts as a location indicator
- Right: Aa settings button + theme toggle (3 solid circle
  swatches: white / amber / black — no emoji, just colored dots)

Reading progress footer:
- Fixed at very bottom of the scroll area (not the window)
- Extremely minimal:
  left side: "Chapter N of Total" in 11px muted Lora
  center: thin full-width progress bar (2px, accent color)
  right side: "~X min left" (word count / wpm, default 250wpm)
- No border, just a 2px top line. Height: 28px.
- This is exactly what Kindle shows.

Typography (the most important thing):
- Font size controlled by useTheme hook via --pm-font-size-base CSS var
- Line height: 1.8 (slightly more generous than current 1.75)
- Max width: 66ch (tighter = more comfortable)
- Paragraph spacing: 1em (NOT 1.2em — paragraphs should breathe,
  not gape)
- First paragraph drop cap: 3.2em, floated left, Cormorant Garamond,
  accent color. Subsequent paragraphs: NO drop cap.
- Text should be left-aligned (NOT justified — justified text
  without hyphenation creates ugly rivers)
- Letter-spacing on body: -0.01em (slightly tighter than default)

Chapter transition:
- Keep the existing fadeInChapter animation (opacity + translateY)
- Add a subtle page-turn feel: on chapter change, previous content
  fades out first (150ms), then new content fades in (350ms).
  Use React key + CSS animation-fill-mode to achieve this.

Display settings panel ("Aa" button):
- Slide-down panel from top bar (not a modal, a panel)
- Font size slider: 14–24px with live preview
- Line spacing: 3 options (compact 1.5 / normal 1.8 / relaxed 2.1)
- Theme selector: 3 large pill buttons (Light / Sepia / Dark)
  with colored background previews
- Font family: 2 options — Lora (serif) / System sans-serif
- All changes reflected live via CSS vars on the root element

Scrollable content area:
- Bottom padding: 80px (clears the progress footer + toolbar)
- Smooth scroll behavior

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 5 — CHAPTER SIDEBAR (clone Play Books chapter drawer)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

- Header: book cover thumbnail (40×60px, rounded 4px) next to
  book title (Cormorant Garamond, 18px) — not just "Chapters"
- Each chapter row:
  - Chapter number: 11px muted, monospaced, fixed 2ch width
  - Chapter title: Lora 14px
  - Thin progress bar UNDER the title showing % read for that
    chapter (use progress_chapter from store to mark current)
  - Active chapter: accent color left border (3px), slightly
    bolder title
- Vertical spine progress: a 2px line on the far left of the
  panel running full height. A colored segment shows overall
  reading progress (chapters_read / total_chapters).

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 6 — BOTTOM ACTION TOOLBAR (redesign)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Remove emoji. Use clean SVG icons (inline, 16×16, currentColor).
Provide SVGs for: arrow-left, book-open, lightning, minus, plus.

Auto-hide: toolbar slides down (translateY 100%) when user
scrolls down 50px, slides back up on scroll up. 300ms ease.
Always visible for 2s after a chapter loads.

Button labels: show text labels on desktop (>=768px), icons-only
on mobile. Tooltip (title attribute) on every button.

Layout (left to right):
  [← Back]  |  [Words]  [RSVP]  |  [A−]  [A+]

Visual: frosted glass background —
  background: var(--pm-color-surface)
  backdrop-filter: blur(12px) saturate(180%)
  border: 1px solid rgba(var(--pm-color-border-rgb), 0.5)
  (add --pm-color-border-rgb as a raw RGB triplet to themes.css
  for each theme so backdrop-filter works correctly)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 7 — RSVP OVERLAY (ORP focus guide)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The RSVP overlay looks fine structurally but needs:
- A vertical red guide line at the ORP letter position
  (position: absolute, 1px wide, red, full-height of word display)
  The ORP letter is centered horizontally — the guide should
  sit centered-ish, shifted based on word length.
  Simplest: put the guide at center of the word display box.
- Word size: 3rem on desktop, 2.25rem on mobile
- Background: rgba blur overlay like the rest of the app
- Keyboard shortcuts: Space = play/pause, Esc = close,
  Left/Right arrows = step back/forward. Add a small keyboard
  hint at the bottom.
- Show word index and total: "word 234 / 4,201" in 11px muted

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 8 — HIGHLIGHT SYSTEM (wire to backend)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

HighlightMenu currently renders but does nothing. Wire it up:

Yellow → "Save Quote":
  POST /books/{id}/highlights
  body: { text, color: 'yellow', chapter_number: currentChapter }
  On success: show a 2s toast "Quote saved"

Green → "Define Word":
  POST /word/define
  body: { word: selectedText, book_id: id, sentence: surrounding }
  On success: show a flip-card popup with the definition
  + "Added to Word Deck" toast
  Re-fetch the word deck (trigger WordDeck refresh)

Pink → "Visualise":
  POST /visualize
  body: { prompt: selectedText, book_id: id }
  On success: open a modal showing the Imagen-generated image
  with the selected quote as caption
  (This triggers Gemini → Imagen pipeline in backend/gemini.py)

HighlightMenu redesign:
- Show three large pill buttons (not just color dots):
  [🟡 Save Quote]  [🟢 Define]  [🩷 Visualise]
- Each button has a colored left accent + label
- Appears above the selection with a small arrow pointer
- Dismisses on outside click or Escape

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 9 — CHATBOT (wire to Gemini backend)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Chatbot/index.jsx currently renders but sends nothing to backend.

Wire it:
- On component mount: GET /books/{id}/chat/default → load history
- On send: POST /chat { book_id, session_id: 'default',
  message: userInput } → append response.reply to chat state
- Show typing indicator (three animated dots) while awaiting
- Auto-scroll to latest message
- If backend returns error (GEMINI_API_KEY missing etc.),
  show a helpful error inline: "AI features require a Gemini
  API key. Add GEMINI_API_KEY to backend/.env"

Chat message bubbles:
- User: right-aligned, accent background, white text, rounded
  16px 16px 4px 16px
- AI: left-aligned, surface background, primary text, rounded
  16px 16px 16px 4px
- Timestamps: 10px muted below each message
- System prompt context is automatic (backend already has it)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TASK 10 — WORD DECK (wire + polish)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

WordDeck/index.jsx has cards hardcoded as []. Wire it:
- On mount: GET /books/{id}/words → set cards state
- Refresh when uiStore.wordDeckRefreshToken changes
  (increment this token from HighlightMenu after green highlight)

Card flip animation: CSS perspective + rotateY transform,
backface-visibility: hidden. 400ms ease-in-out.
Front: word in Cormorant Garamond 28px + part-of-speech badge
Back: definition in Lora 14px + book sentence in italic muted

Add "Quiz Me" button (calls POST /quiz/generate):
- Generates 5 MCQ questions from saved words
- Shows one question at a time in the panel with 4 answer buttons

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DESIGN CONSTRAINTS (non-negotiable)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

- CSS Variables + CSS Modules ONLY. No Tailwind. No inline
  styles except for dynamic computed values.
- All CSS vars: --pm-{category}-{property} prefix.
- Fonts: Lora (body), Cormorant Garamond (headings/display).
  NEVER use system-ui, Inter, Roboto, or Arial.
- Shadows: use --pm-shadow-{sm/md/lg/xl} vars. Never hardcode.
- All three themes must be tested: light / sepia / dark.
  Any component that looks broken in one theme must be fixed.
- Animations: always include @media (prefers-reduced-motion)
  override that disables motion.
- All interactive elements need :focus-visible styles.
- No TypeScript. Plain JSX.
- FastAPI backend: all routes async. Use await throughout.
- google-genai SDK (NOT google-generativeai). Already installed.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
KEY FILES (read all before coding)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

backend/
  main.py, parser.py, gemini.py, db.py, models.py

frontend/src/
  styles/themes.css, styles/global.css, styles/typography.css
  store/index.js, store/readerStore.js, store/uiStore.js,
  store/rsvpStore.js
  hooks/useReader.js, hooks/useHighlight.js, hooks/useRSVP.js,
  hooks/useTheme.js
  api/books.js, api/chapters.js, api/chat.js, api/wordDeck.js,
  api/visualizer.js
  components/Library/index.jsx, Library/Library.module.css
  components/Reader/index.jsx, Reader/Reader.module.css,
  Reader/ChapterSidebar.jsx, Reader/ThemeToggle.jsx,
  Reader/HighlightMenu.jsx
  components/RSVP/index.jsx, RSVP/RSVP.module.css
  components/WordDeck/index.jsx
  components/Chatbot/index.jsx
  components/Visualizer/ (may not exist yet — check first)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DEV COMMANDS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

cd backend && uvicorn main:app --reload    # port 8000
cd frontend && npm run dev                 # port 5173

After fixing parser.py, reparse existing books via:
  curl -X POST http://localhost:8000/admin/reparse/{book_id}
