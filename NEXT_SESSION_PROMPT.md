# PageMind handoff

Start with [AGENTS.md](AGENTS.md). Run `python scripts/agent.py context` for this checkout. For agents outside the repository, `python scripts/agent.py context --portable` includes the instructions.

## Where things stand

- The library imports PDFs and DRM-free reflowable EPUBs locally. Both feed the structured reader. A separate PDF view provides page tools and optional 3D turns. Reader copies keep the original and its notes intact.
- The communication workflow includes phrase practice, Coach and audio, Lab role-play, chat with passage references and RSVP recall. See [reader workflows and settings](docs/reader-tools.md).
- **Save phrase → Library → Practice** now supports local context recall, delayed self-review, usage examples and Markdown export. Existing Lab and RSVP phrases share this deck. Find can narrow by chapter and jump to a specific repeated paragraph. Continue Reading remembers PDF mode and page.
- An older session described PDF-only upload, React 19 and automatic image fallback. Those assumptions are obsolete. Use the live code map and package manifests. [Archived session](docs/history/legacy-session.md) is for historical questions only.

## Evidence and open questions

- Fragmented EPUB imports group continuation files by navigation targets and headings. EPUB 3 page lists and landmarks are excluded from the TOC. Across four samples, grouping preserved the text, type and order of all 21,913 blocks. Multiple chapters inside one XHTML file still need separate handling.

- Run `python scripts/agent.py test all` and the separate `python scripts/agent.py test workflow`. The latter passed in headless Chrome with a synthetic EPUB and PDF. It checks the second occurrence of repeated text after reload, saving phrases from both views, practice persistence and PDF resume. See [remaining priorities](ROADMAP.md#next-priorities).
- Find has paragraph indices. Existing notes still use a text hash and cannot distinguish all repeated occurrences. Browser-only practice data has no restorable backup yet.
- Live smoke checks with one synthetic sentence passed for OpenAI GPT-6 Luna and Sarvam Coach, plus Fish Audio MP3 generation. Luna requires omitting custom temperature. Playback quality, other AI workflows and current account availability need separate checks.
- Real publisher variations, scans, complex PDF reading order and page-turn smoothness on physical devices remain unproven.
- No standing task or paid testing authorization. Use the current request to decide what to change.

When handing off new work, keep this file short. Capture what changed and where, what you verified, what remains uncertain and the next useful check. Keep durable architecture in the [map](docs/agent-map.md).
