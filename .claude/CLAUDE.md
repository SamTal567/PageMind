@../AGENTS.md

# PageMind — Claude Code context

## What this project is
Follow the shared root AGENTS.md and run `python scripts/agent.py context` from the root.
Use the PRD for historical intent and the live code map for current behavior.

## Design skills — READ BEFORE ANY FRONTEND WORK
Before writing any frontend component, UI, layout, or styling, read these files:
1. .claude/skills/frontend-design/SKILL.md
2. .claude/skills/baseline-ui/SKILL.md
3. .claude/skills/fixing-accessibility/SKILL.md
4. .claude/skills/fixing-motion-performance/SKILL.md

## PageMind design rules
- Reading app — typography is the #1 design axis
- Body font: Lora or Playfair Display (serif). Never Inter, Roboto, Arial
- Display font: Cormorant Garamond (headings, chapter titles, wordmarks)
- Three themes via CSS variables: Light (#FAF9F6 bg), Dark (#0F0F0F bg), Sepia (#F5ECD7 bg)
- All colors via CSS variables only — never hardcoded hex in components
- No purple gradients, no generic AI aesthetics
- Mobile-first — every component works as a bottom sheet on small screens
- Animations must respect prefers-reduced-motion
- Icons: inline SVG (16x16, currentColor). Never emoji, never icon fonts
- Frosted glass: use --pm-color-*-rgb triplet vars with rgba() for backdrop-filter compositing

## After every frontend component, always run
1. /baseline-ui — fix spacing, typography, empty states
2. /fixing-accessibility — keyboard nav, ARIA, focus rings
3. /fixing-motion-performance — animation perf + reduced-motion

## Tech stack
- Frontend: React 18 + Vite + Zustand + react-pdf + axios
- Backend: FastAPI + PyMuPDF + aiosqlite + python-multipart
- AI: See the Providers section in docs/agent-map.md before changing any integration.
- Styling: CSS variables + CSS Modules (no Tailwind)
- Desktop (later): Tauri
- Mobile: PWA

## Naming conventions
- Components: PascalCase, one folder per component with index.jsx + Component.module.css
- API functions: camelCase in src/api/
- Backend routes: snake_case
- Database fields: snake_case
- CSS variables: --pm-{category}-{property} (e.g. --pm-color-bg, --pm-font-body)

## API base
Frontend calls VITE_API_BASE_URL or http://localhost:8000 via frontend/src/api/client.js

## Never do these
- Never use Lorem Ipsum — use first paragraph of Pride and Prejudice as placeholder text
- Never hardcode colors in components
- Never use tables for layout
- Never skip loading and error states
- Never skip mobile layout
- Never use emoji as icons (buttons, toggles, nav) — always inline SVG

## Run commands
Use the Setup section in docs/agent-map.md for the isolated API, frontend and checks.
