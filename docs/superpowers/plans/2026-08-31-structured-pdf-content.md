# Structured PDF Content Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve headings, paragraphs, lists, definitions, quotations, code, and scene breaks from newly uploaded text-based PDFs and render them responsively on phones and tablets.

**Architecture:** Extend the existing `paragraphs` sequence with additive semantic metadata and keep `para_index`/`para_hash` as the shared identity for annotations, RAG, media anchors, and progress. Add a pure structured-layout classifier beside the existing parser, opt into it only from new uploads, serialize typed `content_blocks`, and render those blocks with semantic HTML while retaining all legacy fallbacks.

**Tech Stack:** Python 3.12, PyMuPDF 1.28.x, FastAPI, aiosqlite/SQLite, Pydantic, React 18, TanStack Virtual, CSS Modules, Node test runner, Vite, real Chrome.

**Spec:** `docs/superpowers/specs/2026-08-31-structured-pdf-content-design.md`

## Global Constraints

- Structured extraction applies only to newly uploaded PDFs; existing stored books and the Reparse endpoint remain paragraph-only.
- Preserve `text_content`, `paragraphs`, `para_index`, `para_hash`, highlights, annotations, RAG, RSVP, media ordering, and saved progress compatibility.
- No OCR, AI classification, inline bold/italic rendering, subheading sidebar navigation, or fixed-page reproduction.
- Add no backend or frontend dependency.
- Every uncertain semantic classification falls back to `paragraph` without dropping or reordering text.
- Existing books receive `block_type = 'paragraph'` and null semantic metadata through additive, idempotent SQLite migration.
- Do not modify `main`, the existing stash, or any unrelated user-owned work.
- Keep the existing book ID 6 and `backend/pagemind.db` untouched during real-book verification; use an isolated temporary database and storage directory.
- Use `uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt` for backend tests and `npm.cmd` for frontend commands in PowerShell.

## File Map

**Create:**

- `backend/structured_content.py` - pure layout-line and semantic-block classification.
- `backend/tests/test_structured_content.py` - deterministic unit fixtures for semantic classification.
- `frontend/src/components/Reader/StructuredTextBlock.jsx` - semantic React renderer for non-media blocks.
- `frontend/src/components/Reader/StructuredTextBlock.module.css` - phone/tablet semantic block styles.

**Modify:**

- `backend/parser.py` - opt-in structured extraction orchestration and structured media anchoring.
- `backend/db.py` - additive columns and semantic paragraph persistence.
- `backend/models.py` - additive paragraph fields and typed content-block response models.
- `backend/main.py` - upload opt-in, legacy Reparse behavior, and typed content-block grouping.
- `backend/tests/test_parser.py` - PDF-level structured extraction and legacy-mode regressions.
- `backend/tests/test_api.py` - migration, upload/Reparse, API grouping, and compatibility coverage.
- `frontend/src/utils/chapterContent.js` - validate typed API blocks while retaining legacy fallbacks.
- `frontend/src/utils/chapterContent.test.js` - typed-block normalization tests.
- `frontend/src/utils/readerContent.js` - stable keys and child-hash progress for compound blocks.
- `frontend/src/utils/readerContent.test.js` - progress compatibility and structured-block tests.
- `frontend/src/components/Reader/ReaderContent.jsx` - delegate semantic text rendering and restore child anchors.
- `frontend/src/components/Reader/AnnotatedParagraph.jsx` - accept explicit visible text for structured annotation context.
- `frontend/scripts/reader-mobile-layout.mjs` - phone/tablet overflow and two-reload progress gate.
- `ROADMAP.md` - record the completed structured-content capability only after final verification.

---

### Task 0: Finalize the Existing Chapter-Hierarchy Regression

**Files:**

- Modify: `backend/parser.py:82-95, 525-568`
- Test: `backend/tests/test_parser.py`
- Modify: `ROADMAP.md:84-100`

**Interfaces:**

- Consumes: current uncommitted hierarchical TOC fix and its two regression tests.
- Produces: a clean, separately committed baseline where `Beyond Vibe Coding` parses as Front Matter plus Chapters 1-11.

- [ ] **Step 1: Confirm the working tree contains only the intended baseline changes**

Run:

```powershell
git status --short --untracked-files=all
git diff -- backend/parser.py ROADMAP.md
Get-Content backend/tests/test_parser.py
```

Expected: only `ROADMAP.md`, `backend/parser.py`, and `backend/tests/test_parser.py` belong to this baseline fix; the design commit `097b1f6` is already in `HEAD`.

- [ ] **Step 2: Run the focused regression tests**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_parser.py -q
```

Expected: `2 passed`.

- [ ] **Step 3: Run the complete backend suite**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests -q
```

Expected: `54 passed` with only the known dependency/environment warnings.

- [ ] **Step 4: Commit only the baseline fix**

```powershell
git add -- backend/parser.py backend/tests/test_parser.py ROADMAP.md
git diff --cached --check
git diff --cached --name-only
git commit -m "fix: preserve real PDF chapter hierarchy"
```

Expected staged names: exactly the three files above. Do not include the plan file in this commit.

---

### Task 1: Add the Structured Line and Block Classifier

**Files:**

- Create: `backend/structured_content.py`
- Create: `backend/tests/test_structured_content.py`

**Interfaces:**

- Consumes: visual-source-order, non-empty PDF lines that are already header/footer-filtered and drop-cap-repaired. `LayoutLine.page` is the one-based PDF page number. `paragraph_break_before` is precomputed with the existing indentation/vertical-gap rules so the classifier never merges distinct paragraph identities.
- Produces: `LayoutLine`, `classify_page_lines(lines, body_size, heading_levels, scene_break_ys) -> list[dict]`, `reindex_blocks(blocks) -> list[dict]`, and `blocks_to_text(blocks) -> str` for Task 2.
- Contract: every emitted block, including a scene break, has canonical visible `text`; hashes use that visible text (plus a definition label when present) and remain parity-compatible with `parser.compute_para_hash`.

- [ ] **Step 1: Write failing import, heading, paragraph-boundary, hash, and fallback tests**

Create `backend/tests/test_structured_content.py` with these helpers and assertions:

```python
import sys
from pathlib import Path

backend_dir = str(Path(__file__).resolve().parents[1])
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from parser import compute_para_hash
from structured_content import (
    LayoutLine,
    blocks_to_text,
    classify_page_lines,
    reindex_blocks,
    semantic_hash,
)


def line(
    text,
    *,
    y,
    x=72,
    size=10.5,
    font="MinionPro-Regular",
    flags=0,
    page=1,
    break_before=False,
):
    return LayoutLine(
        page=page,
        y=y,
        x=x,
        width=max(20.0, len(text) * size * 0.45),
        text=text,
        size=size,
        font=font,
        flags=flags,
        paragraph_break_before=break_before,
    )


def test_bookmark_headings_clamp_to_reader_levels():
    blocks = classify_page_lines(
        [
            line("AI Models", y=50, size=18.9, font="MyriadPro-SemiboldCond"),
            line("Body text continues here.", y=80),
            line("Model Categories", y=120, size=15.8, font="MyriadPro-SemiboldCond"),
            line("More body text.", y=150),
        ],
        body_size=10.5,
        heading_levels={"ai models": 1, "model categories": 4},
        scene_break_ys=[],
    )
    assert [(block["type"], block.get("level")) for block in blocks] == [
        ("heading", 2), ("paragraph", None), ("heading", 3), ("paragraph", None),
    ]
    assert blocks_to_text(blocks) == "AI Models\n\nBody text continues here.\n\nModel Categories\n\nMore body text."


def test_real_font_heading_requires_observed_surrounding_space():
    blocks = classify_page_lines(
        [
            line("Earlier prose.", y=30),
            line("Unbookmarked Subheading", y=70, size=15.8, font="MyriadPro-SemiboldCond"),
            line("Later prose.", y=105),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [block["type"] for block in blocks] == ["paragraph", "heading", "paragraph"]


def test_page_edge_large_short_line_falls_back_without_fabricated_gap():
    blocks = classify_page_lines(
        [line("Possibly important", y=50, size=15.8), line("ordinary continuation", y=63)],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [block["type"] for block in blocks] == ["paragraph"]
    assert blocks[0]["text"] == "Possibly important ordinary continuation"


def test_wrapped_lines_join_but_precomputed_paragraph_boundary_does_not():
    blocks = classify_page_lines(
        [
            line("First paragraph wraps", y=50),
            line("without losing words.", y=63),
            line("Second paragraph starts.", y=90, x=90, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [(block["type"], block["text"]) for block in blocks] == [
        ("paragraph", "First paragraph wraps without losing words."),
        ("paragraph", "Second paragraph starts."),
    ]
    assert blocks_to_text(blocks) == (
        "First paragraph wraps without losing words.\n\nSecond paragraph starts."
    )


def test_hash_parity_scene_break_and_one_based_page_contract():
    assert semantic_hash("  Visible   words  ") == compute_para_hash("Visible words")
    assert semantic_hash("Explanation", "Term") == compute_para_hash("Term\nExplanation")
    blocks = reindex_blocks([{"type": "scene_break", "text": "* * *", "page": 7}])
    assert blocks_to_text(blocks) == "* * *"
    assert blocks[0]["page"] == 7
    assert blocks[0]["para_hash"] == compute_para_hash("* * *")
```

Add one mixed repeated-word fixture with a bookmark heading, wrapped prose, an explicit paragraph break, and an uncertain short line. Assert the exact ordered block dictionaries excluding computed hashes, the exact `blocks_to_text` result, and exact normalized token-sequence equality between the source lines and rendered block text. This preserves duplicate occurrences while proving no token was dropped, added, or reordered; it is the lossless fallback oracle.

- [ ] **Step 2: Run the focused tests and confirm the missing-module failure**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_structured_content.py -q
```

Expected: collection fails with `ModuleNotFoundError: No module named 'structured_content'`.

- [ ] **Step 3: Implement the minimal pure contracts and conservative heading classifier**

Create `backend/structured_content.py` with this public shape:

```python
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
from typing import Any


@dataclass(frozen=True)
class LayoutLine:
    page: int
    y: float
    x: float
    width: float
    text: str
    size: float
    font: str
    flags: int
    paragraph_break_before: bool = False


def normalize_layout_text(text: str) -> str:
    return " ".join(text.casefold().split())


def semantic_hash(text: str, label: str | None = None) -> str:
    visible = f"{label}\n{text}" if label else text
    clean = " ".join(visible.split())[:80]
    return hashlib.md5(clean.encode("utf-8")).hexdigest()[:8]


def classify_page_lines(
    lines: list[LayoutLine],
    *,
    body_size: float,
    heading_levels: dict[str, int],
    scene_break_ys: list[float],
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    prose: list[LayoutLine] = []

    def flush_prose() -> None:
        if not prose:
            return
        blocks.append({
            "type": "paragraph",
            "text": " ".join(item.text.strip() for item in prose),
            "page": prose[0].page,
        })
        prose.clear()

    for index, line in enumerate(lines):
        if line.paragraph_break_before:
            flush_prose()
        normalized = normalize_layout_text(line.text)
        bookmark_level = heading_levels.get(normalized)
        has_surrounding_lines = 0 < index < len(lines) - 1
        previous_gap = line.y - lines[index - 1].y if index else 0
        next_gap = lines[index + 1].y - line.y if index + 1 < len(lines) else 0
        font_heading = (
            has_surrounding_lines
            and
            line.size >= body_size * 1.35
            and len(line.text.split()) <= 14
            and previous_gap >= body_size * 1.4
            and next_gap >= body_size * 1.4
        )
        if bookmark_level is not None or font_heading:
            flush_prose()
            blocks.append({
                "type": "heading",
                "text": line.text.strip(),
                "level": max(2, min(3, int(bookmark_level))) if bookmark_level is not None else 3,
                "page": line.page,
            })
        else:
            prose.append(line)

    flush_prose()
    return reindex_blocks(blocks)


def reindex_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for index, block in enumerate(blocks):
        if not isinstance(block.get("text"), str):
            raise ValueError("every structured block requires canonical visible text")
        block["index"] = index
        block["para_hash"] = semantic_hash(block["text"], block.get("label"))
    return blocks


def blocks_to_text(blocks: list[dict[str, Any]]) -> str:
    visible = []
    for block in blocks:
        if block.get("label"):
            visible.append(f"{block['label']}\n{block['text']}")
        else:
            visible.append(block["text"])
    return "\n\n".join(part for part in visible if part.strip())
```

Add only the minimal helper(s) needed for these tests; do not implement Task 2 semantic types yet. A bookmark match clamps to reader level 2 or 3. An unbookmarked heading requires `size >= body_size * 1.35`, short text, and actual preceding and following vertical-space evidence; page edges do not receive synthetic gaps. Flush prose before any explicit `paragraph_break_before` or heading. Everything uncertain remains paragraph text in source order. `scene_break_ys` is reserved for Task 2, but the indexing/serialization contract must already accept a canonical `{ "type": "scene_break", "text": "* * *", "page": ... }` block.

- [ ] **Step 4: Run focused tests**

Run the Task 1 Step 2 command.

Expected: all current structured-content tests pass, including import bootstrap, paragraph identity, hash parity, level clamping, font-heading, scene-break, page-number, and lossless-order checks.

- [ ] **Step 5: Commit the classifier foundation**

```powershell
git add -- backend/structured_content.py backend/tests/test_structured_content.py
git diff --cached --check
git commit -m "feat: classify structured PDF headings"
```

---

### Task 2: Classify Lists, Definitions, Quotes, Code, and Scene Breaks

**Files:**

- Modify: `backend/structured_content.py`
- Test: `backend/tests/test_structured_content.py`

**Interfaces:**

- Consumes: Task 1 `LayoutLine` and `classify_page_lines`.
- Produces: blocks with exact metadata keys `type`, `text`, `page`, `level`, `list_kind`, `marker`, `label`, `index`, and `para_hash` as applicable.
- Extends: `classify_page_lines(..., body_margin_x: float | None = None)`. Task 3 passes the parser's detected `left_margin`; unit fixtures pass it explicitly. When absent, infer the minimum X of body-sized lines only for Task 1 compatibility.
- List metadata boundary: classifier `list_kind` -> DB `list_kind` -> API item `kind`; classifier `marker` -> DB `list_marker` -> API item `marker`; classifier `level` -> DB `block_level` -> API item `level`.

- [ ] **Step 1: Add failing tests for the remaining semantic types**

Add explicit fixtures containing:

```python
def test_definition_and_wrapped_bullets_preserve_grouping():
    blocks = classify_page_lines(
        [
            line("Speed optimized", y=50, font="MinionPro-It"),
            line("These prioritize quick responses and", y=63, x=90, break_before=True),
            line("rapid iteration.", y=76, x=90, break_before=True),
            line("• First recommendation wraps", y=105, x=81, break_before=True),
            line("onto its second line.", y=118, x=90, break_before=True),
            line("2. Second recommendation.", y=140, x=81, break_before=True),
            line("Its supporting detail continues.", y=153, x=90, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks[0] == {
        "type": "definition",
        "label": "Speed optimized",
        "text": "These prioritize quick responses and rapid iteration.",
        "page": 1,
        "index": 0,
        "para_hash": compute_para_hash(
            "Speed optimized\nThese prioritize quick responses and rapid iteration."
        ),
    }
    assert blocks[1:] == [
        {
            "type": "list_item",
            "list_kind": "unordered",
            "marker": "•",
            "level": 0,
            "text": "First recommendation wraps onto its second line.",
            "page": 1,
            "index": 1,
            "para_hash": compute_para_hash(
                "First recommendation wraps onto its second line."
            ),
        },
        {
            "type": "list_item",
            "list_kind": "ordered",
            "marker": "2.",
            "level": 0,
            "text": "Second recommendation. Its supporting detail continues.",
            "page": 1,
            "index": 2,
            "para_hash": compute_para_hash(
                "Second recommendation. Its supporting detail continues."
            ),
        },
    ]
    assert blocks_to_text(blocks) == (
        "Speed optimized\nThese prioritize quick responses and rapid iteration.\n\n"
        "First recommendation wraps onto its second line.\n\n"
        "Second recommendation. Its supporting detail continues."
    )


def test_monospace_code_keeps_newlines_and_scene_break_order():
    blocks = classify_page_lines(
        [
            line("def greet(name):", y=50, x=90, font="Courier"),
            line("    return f'Hi {name}'", y=63, x=90, font="Courier", break_before=True),
            line("Following prose.", y=105, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[90],
        body_margin_x=72,
    )
    assert [b["type"] for b in blocks] == ["code", "scene_break", "paragraph"]
    assert blocks[0]["text"] == "def greet(name):\n    return f'Hi {name}'"
    assert blocks[1]["text"] == "* * *"
    assert blocks[1]["para_hash"] == compute_para_hash("* * *")
```

Add a nested-list fixture at marker X coordinates `81` and `105` with `body_margin_x=72`, `body_size=10.5`, and real `break_before=True` continuation lines. Compute `level = floor(max(0, marker_x - body_margin_x) / (body_size * 2))`; assert exact levels `0` and `1`, markers, kinds, pages, indices, hashes, and source order.

Add positive fixtures in which `break_before=True` is suppressed only after a semantic continuation is proven: a hanging list continuation, consecutive monospaced code lines preserving indentation, a consistently indented definition description, and a two-line quote run. Add matching near-miss fixtures with the same flags but missing the required marker/font/indent/style evidence; they must remain separate paragraphs. Prose beginning with `-` or `2026.` remains paragraph text without hanging-indent or neighboring-marker evidence.

Add canonical identity assertions: a list marker and kind are structural and do not participate in `para_hash` or `blocks_to_text`; changing only those fields preserves `semantic_hash(text)`. Definition labels do participate. Compare normalized semantic source tokens (with structural markers removed) to `blocks_to_text` tokens exactly so duplicates and order are preserved.

Add bounded dehyphenation fixtures: `inter-` followed by lowercase `national` in a proven wrapped continuation becomes `international`; an in-line literal compound such as `well-known`, marker text, and code text remain byte-for-byte unchanged. Recognized soft-wrap endings are ASCII `-` and U+00AD only, require an alphabetic preceding character plus a lowercase alphabetic next-line start, and never cross an un-suppressed paragraph boundary. Assert emitted text and `compute_para_hash` parity.

Add a scene-break multiplicity fixture. Sort/deduplicate coordinates, ignore coordinates before the first or after the last line, and retain the existing at-most-one marker per inter-line gap behavior. Assert canonical `text="* * *"`, exact source order, indices, and hashes.

- [ ] **Step 2: Run the focused tests and verify semantic-type failures**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_structured_content.py -q
```

Expected: after Task 1 is green, the appended tests first fail because `body_margin_x` is not yet accepted, then fail as semantic assertions until the remaining classifiers and metadata are implemented.

- [ ] **Step 3: Implement conservative classifiers**

Add compiled marker patterns and focused helpers:

```python
_UNORDERED_MARKER_RE = re.compile(r"^\s*([•◦▪‣*-])\s+(.+)$")
_ORDERED_MARKER_RE = re.compile(r"^\s*((?:\d+|[A-Za-z]|[ivxlcdm]+)[.)])\s+(.+)$", re.I)


def _font_traits(line: LayoutLine) -> tuple[bool, bool, bool]:
    name = line.font.casefold()
    return (
        bool(line.flags & 16) or "bold" in name or "semibold" in name,
        bool(line.flags & 2) or "italic" in name or name.endswith("-it"),
        bool(line.flags & 8) or any(token in name for token in ("mono", "courier", "consolas")),
    )
```

Extend the public signature with keyword-only `body_margin_x: float | None = None`. If it is absent, infer the minimum X among non-heading lines whose size is at most `body_size * 1.3`. For list markers, compute `level = floor(max(0, marker_x - body_margin_x) / (body_size * 2))`.

Implement an explicit look-ahead state machine in priority order after heading detection. `paragraph_break_before` remains a hard prose boundary by default. Suppress it only after the current line is proven to continue the active semantic run by the rules below; never clear or mutate the source flag globally:

- Code: require at least two consecutive monospaced lines plus preserved X/leading-whitespace run shape. Merge with newline preservation even when later code lines carry `paragraph_break_before=True`; a lone monospaced or mismatched-indentation line falls back to prose.
- Scene break: sort/deduplicate supplied Y coordinates, ignore page-edge coordinates, and emit at most one canonical `{ "type": "scene_break", "text": "* * *", ... }` per inter-line gap.
- List: accept a marker only with a proven hanging continuation or a neighboring marked item. Estimate `content_indent = marker_x + max(body_size, len(marker) * body_size * 0.55)`. A continuation has no marker, stays on the same page, and begins within `body_size * 0.6` of that content indent; only then may its `paragraph_break_before=True` be suppressed. Preserve `marker`, `list_kind`, and computed `level` separately; marker/kind do not participate in canonical text/hash.
- Definition: require a short emphasized term plus at least two description lines consistently indented at least `body_size` beyond the term X (within `body_size * 0.6` of one another). Suppress their break flags only after the full shape is proven. End at a heading, marker, new emphasized term, or an unproven paragraph boundary.
- Quote: require at least two lines that share an indent at least `body_size * 2` beyond `body_margin_x` within `body_size * 0.6`; alternatively require at least two italic lines with explicit opening/closing quotation punctuation. Suppress break flags only inside that proven run. A lone indented/italic line remains prose.
- Dehyphenation: only prose, list, definition, and quote continuations may join trailing ASCII `-` or U+00AD when preceded by an alphabetic character and followed by a lowercase alphabetic start. Never rewrite code, structural markers, an inline literal compound, or text across an un-suppressed boundary.

After classification, call the same Task 1 `reindex_blocks` once. Verify every emitted block has canonical `text`, one-based `page`, sequential `index`, and an independently computed `para_hash`.

- [ ] **Step 4: Run the focused and complete structured unit tests**

Run the Task 2 Step 2 command.

Expected: all structured-content tests pass with exact text and metadata assertions.

- [ ] **Step 5: Commit the complete classifier**

```powershell
git add -- backend/structured_content.py backend/tests/test_structured_content.py
git diff --cached --check
git commit -m "feat: preserve PDF lists and semantic blocks"
```

---

### Task 3: Integrate Structured Blocks with Chapter and Media Extraction

**Files:**

- Modify: `backend/parser.py:231-249, 417-902`
- Modify: `backend/structured_content.py`
- Test: `backend/tests/test_parser.py`
- Test: `backend/tests/test_pdf_media.py`

**Interfaces:**

- Consumes: `classify_page_lines`, `reindex_blocks`, and `blocks_to_text` from Task 2.
- Produces: `extract_chapters(pdf_path, media_output_dir=None, structured_text=False)` and optional `chapter["blocks"]`; each media item retains `after_para_index` anchored to the active text-block sequence.

- [ ] **Step 1: Add a failing structured-PDF integration fixture**

First freeze default-mode output from a deterministic two-page PyMuPDF fixture containing a repeated running header, decorative drop cap, paragraph indent/gap, and media. Assert exact chapter titles/text, absence of `blocks`, paragraph hashes, and media `after_para_index` values before changing the common extraction path.

Create a structured fixture in `backend/tests/test_parser.py` with a level-2 chapter bookmark, level-3/4 internal bookmarks, 18.9/15.8pt headings, 10.5pt body, an explicit bullet, and a second page. Include a ligature/NBSP or mapped mojibake sequence. Assert:

```python
chapters = extract_chapters(str(pdf_path), structured_text=True)
assert [block["type"] for block in chapters[0]["blocks"]] == [
    "heading", "paragraph", "heading", "list_item",
]
assert [block.get("level") for block in chapters[0]["blocks"] if block["type"] == "heading"] == [2, 3]
assert chapters[0]["text_content"] == blocks_to_text(chapters[0]["blocks"])

legacy = extract_chapters(str(pdf_path))
assert "blocks" not in legacy[0]
assert legacy == expected_frozen_legacy_chapters
```

Assert the structured `blocks_to_text`, every block hash, and `text_content` use the same final `_sanitize_text` visible wording as legacy extraction, without normalizing code newlines a second time. Monkeypatch classification to fail for the Unicode fixture's second page and assert the fallback block text/hashes still match that normalized legacy page slice.

Add a no-TOC shared-page fixture with two real chapter headings and a media item below the second heading. Assert both chapters are nonempty, each owns exactly its own words with no duplication, the boundary heading text is represented only by the chapter title (not a body block), and the media belongs to the second chapter at its exact final block index.

Add a two-page media fixture with known block indices and assert exact structured and default `after_para_index` values, including a media-before-first-text case returning `-1`. Preserve the existing nearest-preceding-heading chapter selection.

- [ ] **Step 2: Run the focused parser/media tests and confirm signature failure**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_parser.py backend/tests/test_pdf_media.py -q
```

Expected: new tests fail because `extract_chapters` does not accept `structured_text`.

- [ ] **Step 3: Cache sanitized rich layout lines without changing legacy output**

Add defaulted `source_ordinal: int = -1` to `LayoutLine`, then add `_extract_layout_lines(page, page_number) -> list[LayoutLine]` to `backend/parser.py`. Build each raw line from one `page.get_text("dict", sort=True)` traversal and assign a stable source-order ordinal. Use the font of the longest non-empty span as the primary font (earliest span wins ties), OR all span flags, and retain the maximum span size and line bounding box. Derive the legacy tuples from those same raw records, then keep `_strip_headers_footers` and `_merge_drop_caps` as the authoritative layout sanitization pipeline.

Add a bounded adapter that rebuilds structured `LayoutLine` values from the sanitized tuples. For each tuple, select exactly one unused raw candidate in ordinal order using `(y, x)` plus either exact raw text or, for a drop-cap merge, raw target text as a suffix of the repaired tuple. On no unique candidate, retain the sanitized tuple text/size/width with neutral `font=""`, `flags=0`, and `source_ordinal=-1`; never drop or substitute visible text. A matched drop-cap target keeps the target line's metadata and repaired combined text, while the consumed decorative glyph is absent.

Run `_sanitize_text` exactly once on each repaired tuple's text before constructing the final structured line, discarding only a line that becomes blank. Do not sanitize `blocks_to_text` afterward, because code whitespace/newlines are intentional. Compute `paragraph_break_before` from these Unicode-normalized tuples with the exact existing `_detect_paragraph_style` indent/gap conditions used to create `page_texts`. Store only these normalized, repaired values plus the detected `left_margin` under `page_cache[page_num]["layout_lines"]` and `page_cache[page_num]["left_margin"]`; keep `page_cache[page_num]["lines"]` and all default `structured_text=False` output unchanged.

Add focused assertions for mixed spans and duplicate coordinates: primary font/flags follow the deterministic policy; each raw candidate is consumed at most once; the target line metadata is retained for a drop-cap merge; and the consumed glyph never returns. The repeated-header/drop-cap integration assertion must show `blocks_to_text` contains neither the filtered header nor a duplicate glyph and exactly matches the existing normalized visible words in source order.

- [ ] **Step 4: Add chapter-owned fragment orchestration**

Add this pure fragment composition interface to `backend/structured_content.py`:

```python
@dataclass(frozen=True)
class PageFragment:
    page: int
    lines: tuple[LayoutLine, ...]
    legacy_text: str
    heading_levels: dict[str, int]
    scene_break_ys: tuple[float, ...]
    body_margin_x: float


def extract_chapter_blocks(
    fragments: list[PageFragment],
    *,
    body_size: float,
    chapter_title: str,
) -> list[dict[str, Any]]:
    """Classify ordered chapter-owned page fragments with local fallback."""
```

Each fragment contains only lines owned by that chapter on that page, so two chapters may have distinct fragments with the same one-based page. Build `legacy_text` from those same normalized lines, paragraph flags, and in-fragment scene breaks; it is the exact local fallback slice. The boundary line used as the chapter title and any consumed multiline-title lines are omitted from body fragments.

Inside `extract_chapter_blocks`, call `classify_page_lines` per fragment with its heading levels, scene breaks, and body margin. Use adapter-calculated `paragraph_break_before` values, including true flags inside proven semantic runs. If classification raises, log the one-based page plus fixed `structured_classification` stage with `exc_info=True`, without interpolating source text or the exception message, then convert only that fragment's normalized `legacy_text` into ordinary paragraph blocks. Continue with later fragments and reindex the combined chapter once.

In `extract_chapters`, retain a normalized copy of every valid TOC entry before chapter-level filtering as `(level, normalize_layout_text(_sanitize_text(title)), one_based_page)`. For each selected chapter marker, collect only later entries with greater depth until the next selected marker; map the first descendant depth to heading level 2 and every deeper depth to level 3. A same-title descendant after the next chapter marker belongs only to that next chapter. Convert cache access explicitly with `page_cache[one_based_page - 1]`.

Build `_structured_fragments` alongside the existing chapter ownership logic, never by reconstructing inclusive page ranges afterward. Tier 1 adds each owned page's selected lines, excluding one exact chapter-title boundary line. Tier 2 opens/closes a fragment at the same line indices/Y boundaries that create/append chapters, so a shared page is sliced without loss or duplication. Preserve the existing `_heading_positions` ownership logic for media. After the existing final legacy cleanup, only when `structured_text=True`, classify the fragments, attach `blocks`, and replace `text_content` with `blocks_to_text(blocks)`. If Tier 3 replaced a chapter and no exact fragments survive, emit conservative ordinary paragraph blocks from that final sanitized chapter text rather than guessing semantic/page slices.

Add parser tests proving descendant ownership and one-based mapping: a level-2 chapter with level-3/4 children produces internal levels 2/3 on source pages 1/2, while an identical descendant title in the next chapter is not used by the previous one. Monkeypatch `classify_page_lines` to raise only for the fixture's second fragment/page and assert earlier fragments remain structured, only that normalized fragment becomes paragraph blocks, all words/order/hashes remain correct, and extraction does not raise.

- [ ] **Step 5: Anchor media to structured page indices**

Add a helper in `backend/parser.py`:

```python
def _media_anchor_index(chapter: dict, source_page: int) -> int:
    blocks = chapter.get("blocks")
    if blocks is not None:
        eligible = [b["index"] for b in blocks if b.get("page") is not None and b["page"] <= source_page]
        return eligible[-1] if eligible else -1
    paragraphs = extract_paragraphs(chapter["text_content"])
    if not paragraphs:
        return -1
    page_end = chapter.get("_page_end_offsets", {}).get(source_page, len(chapter["text_content"]))
    prefix_index = len(extract_paragraphs(chapter["text_content"][:page_end])) - 1
    return min(prefix_index, len(paragraphs) - 1)
```

Use this helper in the existing media loop, preserving the current nearest-preceding-heading chapter selection, legacy clamp, and page-granular contract. Assert exact zero-based indices in both modes, including `-1` before any eligible text.

- [ ] **Step 6: Run focused and full backend suites**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_parser.py backend/tests/test_structured_content.py backend/tests/test_pdf_media.py -q
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests -q
```

Expected: all tests pass; no legacy text or media test changes are weakened.

- [ ] **Step 7: Commit parser integration**

```powershell
git add -- backend/parser.py backend/structured_content.py backend/tests/test_parser.py backend/tests/test_pdf_media.py
git diff --cached --check
git commit -m "feat: extract structured chapter content"
```

---

### Task 4: Persist and Serve Typed Content Blocks

**Files:**

- Modify: `backend/db.py:177-241, 470-493`
- Modify: `backend/models.py:39-77`
- Modify: `backend/main.py:107-127, 164-220, 275-303, 338-390`
- Test: `backend/tests/test_api.py`

**Interfaces:**

- Consumes: optional `chapter["blocks"]` from Task 3.
- Produces: additive paragraph metadata, upload-only structured persistence, legacy Reparse persistence, and validated typed `content_blocks` including grouped lists.

- [ ] **Step 1: Write failing legacy-migration and persistence tests**

Create an isolated SQLite file with the exact old `paragraphs` schema and one pre-existing row, point `init_db()` at it, and run `init_db()` twice. Assert both runs succeed, the old row reads with `block_type='paragraph'` and null semantic metadata, and `PRAGMA table_info(paragraphs)` contains:

```python
expected = {"block_type", "block_level", "list_kind", "list_marker", "label", "source_page"}
assert expected <= {row["name"] for row in columns}
```

Insert one old-style paragraph and one semantic block through `insert_paragraphs`; assert the old row defaults to `paragraph` and the semantic row round-trips exact type, level, list kind/marker, label, and one-based source page after the second initialization.

Add two core-upload cleanup tests: one makes parsing raise after the generated PDF is saved; the other makes `insert_paragraphs` raise after book/chapter insertion. Assert each response fails, no book/chapter/paragraph row remains, the generated source PDF is removed, and `rag.auto_index_book_background` is never scheduled. This proves parser and transaction failures cannot leave a partial book or orphan source file.

- [ ] **Step 2: Run the focused API tests and verify missing-column failures**

Run:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_api.py -q
```

Expected: the new tests first fail for the missing `insert_book(commit=...)` signature and/or missing legacy columns, then for semantic persistence, cleanup, or grouping assertions.

- [ ] **Step 3: Add idempotent columns and semantic inserts**

Extend the `paragraphs` create statement for new databases. For old databases, read `PRAGMA table_info(paragraphs)` once and issue one explicit `ALTER TABLE ... ADD COLUMN` only for each missing semantic column; do not catch-and-ignore arbitrary SQL exceptions. Commit only after all required columns are present. Update `insert_paragraphs` to insert:

```python
(
    book_id,
    chapter_id,
    p["index"],
    p["para_hash"],
    p["text"],
    p.get("type", "paragraph"),
    p.get("level"),
    p.get("list_kind"),
    p.get("marker"),
    p.get("label"),
    p.get("page"),
)
```

Keep the public function name and `commit` behavior unchanged.

Add `commit: bool = True` to `insert_book`, matching `insert_chapters` and `insert_paragraphs`, and commit only when requested. Existing callers retain the current default behavior.

- [ ] **Step 4: Add failing upload/Reparse and API grouping tests**

Update every upload-path `extract_chapters` fake to accept `structured_text: bool = False` (or `**kwargs`), then prove:

```python
extract_mock.assert_called_once_with(saved_path, media_output_dir=ANY, structured_text=True)
```

For Task 3's shared-page and forced-fallback structured fixtures, upload into the isolated API database and assert persisted paragraph rows exactly match the parser blocks' ordered indices, hashes, normalized text, semantic metadata, and one-based pages.

Keep Reparse fakes on the legacy two-argument shape and prove `/admin/reparse/{book_id}` passes no `structured_text` keyword. Add direct Pydantic validation tests for every supported block variant; reject an unknown type, invalid list kind, invalid heading level, and non-positive structured `source_page`.

Add one chapter response fixture with heading, two adjacent nested list items, definition, paragraph, quote, code, and scene break rows; assert exact public types, hashes, source pages, and list metadata. Add a second fixture with media anchored after the first of two consecutive list-item rows and assert exact order:

```python
assert [block["type"] for block in body["content_blocks"]] == [
    "heading", "list", "image", "list", "definition", "paragraph",
]
assert [item["para_hash"] for item in body["content_blocks"][1]["items"]] == ["list-a"]
assert [item["para_hash"] for item in body["content_blocks"][3]["items"]] == ["list-b"]
assert [
    (item["kind"], item["marker"], item["level"], item["source_page"])
    for block in (body["content_blocks"][1], body["content_blocks"][3])
    for item in block["items"]
] == [("unordered", "•", 0, 39), ("unordered", "◦", 1, 39)]
```

Retain a separate no-intervening-media assertion that the same two items group into one list. Assert every structured text variant emits exact one-based `source_page`; a deliberately legacy paragraph may emit null. Assert `page`, `block_type`, `block_level`, `list_kind`, and `list_marker` never leak into public payloads. For `paragraphs`, assert the same row exposes additive public `type`, `level`, `kind`, `marker`, `label`, and `source_page` while old paragraph-only responses remain valid.

- [ ] **Step 5: Implement typed models and response grouping**

Add defaulted public semantic fields to `ParagraphRecord`: `type`, `level`, `kind`, `marker`, `label`, and `source_page`. Add a `to_paragraph_record(row)` mapper from DB names and default legacy/null rows to `type="paragraph"` with null metadata.

Replace the paragraph-only content block model with separate Pydantic models for heading, paragraph, list, definition, quote, code, scene break, image, and table. Define the top-level item as `Annotated[Union[...], Field(discriminator="type")]` with one literal `type` per variant. Use a separate untagged `ListItemRecord` for grouped children because grouping removes `type`; constrain `kind` to `Literal["ordered", "unordered"]`, heading `level` to `Literal[2, 3]`, list level to `ge=0`, and non-null structured `source_page` to `ge=1`.

In `main.py`, add `to_text_block(row)` and fold consecutive `list_item` rows after text/media interleaving. Classifier key `page` is internal only: persistence writes it to the `source_page` column, and `to_text_block` must emit `source_page=row["source_page"]` for every applicable API block. For list items, map DB `list_kind` to API `kind`, DB `list_marker` to API `marker`, and DB `block_level` to API `level`; do not leak DB/internal key names. Define `source_page: int | None` on the corresponding Pydantic text-block models and assert exact one-based values and list metadata in the API grouping test.

```python
def group_list_blocks(blocks: list[dict]) -> list[dict]:
    grouped = []
    for block in blocks:
        if block["type"] == "list_item":
            if not grouped or grouped[-1]["type"] != "list":
                grouped.append({"type": "list", "items": []})
            grouped[-1]["items"].append({key: value for key, value in block.items() if key != "type"})
        else:
            grouped.append(block)
    return grouped
```

Build the ungrouped stream in exact `para_index`/media-anchor order first, inserting media immediately after its stored anchor, and only then call `group_list_blocks`. A media block must split list groups; adjacent list items without media still group together.

- [ ] **Step 6: Opt in only from upload**

Change upload to:

```python
chapters = pdf_parser.extract_chapters(
    file_path,
    media_output_dir=temp_dir,
    structured_text=True,
)
```

Persist `ch_data.get("blocks") or pdf_parser.extract_paragraphs(ch_data["text_content"])`. Leave the Reparse extraction call and legacy `extract_paragraphs` path unchanged.

Wrap metadata detection, structured extraction, no-chapter validation, and book/chapter/text insertion in one core-import failure boundary. The explicit DB portion is one transaction:

```python
try:
    await db.execute("BEGIN")
    book_id = await database.insert_book(
        db,
        title=meta["title"],
        author=meta["author"],
        file_path=str(file_path),
        commit=False,
    )
    await database.insert_chapters(db, book_id, chapters, commit=False)
    # Insert every chapter's structured or legacy text blocks with commit=False.
    await db.commit()
except Exception:
    await db.rollback()
    file_path.unlink(missing_ok=True)
    raise
```

If metadata/extraction fails before `BEGIN`, still remove the generated source PDF. Update upload-only parser fakes for the new keyword; leave Reparse calls/fakes unchanged. Keep optional media finalization outside this text transaction and retain its current isolated cleanup behavior, so media failure still leaves a readable committed text import and its source PDF. Schedule RAG only after the text transaction succeeds (media failure remains non-fatal); assert success schedules it once and every core failure schedules it zero times.

- [ ] **Step 7: Run focused and full backend suites**

Run the Task 4 Step 2 command, then the full backend command from Task 3 Step 6.

Expected: all tests pass and old response fixtures still serialize as paragraphs.

- [ ] **Step 8: Commit persistence and API support**

```powershell
git add -- backend/db.py backend/models.py backend/main.py backend/tests/test_api.py
git diff --cached --check
git commit -m "feat: serve structured PDF content blocks"
```

---

### Task 5: Render Semantic Blocks and Preserve Progress

**Files:**

- Create: `frontend/src/components/Reader/StructuredTextBlock.jsx`
- Create: `frontend/src/components/Reader/StructuredTextBlock.module.css`
- Modify: `frontend/src/components/Reader/AnnotatedParagraph.jsx:8-51`
- Modify: `frontend/src/components/Reader/ReaderContent.jsx:20-190`
- Modify: `frontend/src/utils/chapterContent.js`
- Modify: `frontend/src/utils/chapterContent.test.js`
- Modify: `frontend/src/utils/readerContent.js`
- Modify: `frontend/src/utils/readerContent.test.js`

**Interfaces:**

- Consumes: typed `content_blocks` from Task 4.
- Produces: validated frontend blocks, semantic HTML, stable keys, version-2 progress compatibility, and child-hash restore inside compound lists.

- [ ] **Step 1: Add failing normalizer tests for every API block type**

Extend `chapterContent.test.js` with a response containing heading, a two-level list, definition, quote, code, scene break, paragraph, and media. Assert all valid types survive in order and the list children retain exact API `kind`, `marker`, `level`, `source_page`, `index`, and `para_hash` values; internal names such as `list_kind`, `list_marker`, and `block_level` must not be required by the client. A malformed semantic block with usable `text` must become a normal paragraph with the same hash/text; only a block without usable text may be dropped. An unknown type must not remove adjacent paragraphs.

- [ ] **Step 2: Add failing progress tests for compound lists and legacy positions**

Update `readerContent.test.js` to expect:

```javascript
const blocks = [
  { type: 'heading', index: 0, para_hash: 'heading-a', text: 'Heading', level: 2 },
  { type: 'list', items: [
    { index: 1, para_hash: 'item-a', text: 'A', kind: 'unordered', level: 0 },
    { index: 2, para_hash: 'item-b', text: 'B', kind: 'unordered', level: 1 },
  ] },
]

assert.deepEqual(resolveReadingPosition(
  JSON.stringify({ version: 2, paraHash: 'item-b', paraIndex: 2 }),
  blocks,
), { blockIndex: 1, childHash: 'item-b' })
```

Retain tests for legacy numeric values and existing paragraph version-2 JSON.

Add a table-driven assertion that `estimateContentBlockSize(block)` returns a finite positive number for paragraph, heading, list, definition, quote, code, scene break, image, and table fixtures. Media fixtures must include positive width/height; semantic text fixtures intentionally omit them.

- [ ] **Step 3: Run frontend tests and confirm failures**

Run:

```powershell
npm.cmd test
```

Working directory: `frontend`.

Expected: new semantic normalization and compound progress assertions fail.

- [ ] **Step 4: Implement validators and addressable-anchor helpers**

In `chapterContent.js`, validate required fields for each type and keep the paragraph/raw-text fallbacks. In `readerContent.js`, add:

```javascript
export function getReadingAnchors(block) {
  if (block?.type === 'list') return block.items ?? []
  return block?.para_hash ? [block] : []
}

export function resolveReadingPosition(saved, blocks) {
  // Accept legacy numeric and version-2 JSON. Return
  // { blockIndex, childHash } for a matching paragraph or list child.
}

export function estimateContentBlockSize(block) {
  if (block?.type === 'image' || block?.type === 'table') {
    const ratio = block.height / block.width
    return Math.min(700, Math.max(160, 720 * ratio)) + 48
  }
  if (block?.type === 'list') return Math.max(96, (block.items?.length ?? 1) * 64)
  if (block?.type === 'code') return 180
  if (block?.type === 'scene_break') return 48
  if (block?.type === 'heading') return 96
  return 150
}
```

Expand `getContentBlockKey` for every semantic type. Keep media keys unchanged.

- [ ] **Step 5: Implement the semantic renderer**

Create `StructuredTextBlock.jsx` with a switch mapping heading, paragraph, list, definition, quote, code, and scene break to the HTML elements defined by the spec. Use `AnnotatedParagraph` for paragraph, each `<li>` body, definition explanation, quote, and code. Do not show annotation controls on headings or scene breaks. Apply highlights to each annotatable block's plain text.

Add an optional `passageText` prop to `AnnotatedParagraph`. When it is a string, `getRawText()` returns it directly; otherwise preserve the current child-inspection fallback. Pass the original plain block/item text from every structured annotation wrapper so nested `<li>`, `<blockquote>`, and `<pre><code>` elements open the annotation modal with correct context.

For nested lists, transform the ordered item sequence into nested `<ul>`/`<ol>` nodes according to each item's `kind` and `level`; clamp a jump of more than one level to the next available level instead of producing invalid markup.

- [ ] **Step 6: Delegate rendering and restore child anchors**

In `ReaderContent.jsx`, retain `PdfMediaBlock` for image/table and delegate all other types to `StructuredTextBlock`. Replace the current paragraph-or-media `estimateSize` branch with `estimateContentBlockSize(block)` so semantic blocks never use media dimensions. Add `data-reading-anchor` and `data-para-hash` to annotatable units. When restoring:

1. Scroll the virtualizer to `resolved.blockIndex`.
2. If `resolved.childHash` exists, locate the matching child after measurement and adjust the reader container scroll by its offset.
3. When saving, inspect visible child bounds inside the first visible compound block and serialize that child's existing version-2 hash/index shape.

- [ ] **Step 7: Run tests and production build**

Run in `frontend`:

```powershell
npm.cmd test
npm.cmd run build
```

Expected: all Node tests pass and Vite completes with zero errors.

- [ ] **Step 8: Commit reader support**

```powershell
git add -- frontend/src/components/Reader/StructuredTextBlock.jsx frontend/src/components/Reader/StructuredTextBlock.module.css frontend/src/components/Reader/AnnotatedParagraph.jsx frontend/src/components/Reader/ReaderContent.jsx frontend/src/utils/chapterContent.js frontend/src/utils/chapterContent.test.js frontend/src/utils/readerContent.js frontend/src/utils/readerContent.test.js
git diff --cached --check
git commit -m "feat: render structured PDF content"
```

---

### Task 6: Verify Phone, Tablet, and the Actual Book

**Files:**

- Modify: `frontend/scripts/reader-mobile-layout.mjs`
- Modify: `ROADMAP.md`
- Test: `backend/tests/test_structured_content.py`
- Test: `backend/tests/test_parser.py`

**Interfaces:**

- Consumes: completed backend/API/reader vertical slice.
- Produces: deterministic phone/tablet browser gate, isolated actual-book evidence, updated roadmap, and final verified branch state.

- [ ] **Step 1: Extend the browser fixture before changing CSS**

Add structured fixture markup to `reader-mobile-layout.mjs` for an `<h2>`, nested list, definition, quote, and long code line. Run the same fixture at exact shells `390x844` and `820x1180`. Assert for both:

```javascript
assert.ok(readerRight <= shellRight, 'reader must not overflow its shell')
assert.ok(codeRight <= codeContainerRight, 'code overflow must remain inside its scroller')
assert.equal(getComputedStyle(list).listStyleType === 'none', false)
```

Keep the two real reloads and extend the saved hash fixture to restore the second item of a grouped list.

- [ ] **Step 2: Run the browser gate and observe any CSS failure**

Run in `frontend`:

```powershell
npm.cmd run test:browser
```

Expected before final CSS tuning: at least one new structure/overflow assertion may fail; record the exact metric rather than weakening it.

- [ ] **Step 3: Apply the smallest responsive CSS corrections**

In `StructuredTextBlock.module.css`, use bounded rules such as:

```css
.heading2 { font-size: clamp(1.35rem, 4vw, 1.8rem); }
.heading3 { font-size: clamp(1.15rem, 3.2vw, 1.45rem); }
.list { padding-inline-start: clamp(1.25rem, 5vw, 2rem); }
.definition { margin-inline: 0; }
.code { max-width: 100%; overflow-x: auto; white-space: pre; }

@media (max-width: 600px) {
  .list { padding-inline-start: 1.25rem; }
  .quote { margin-inline: 0.5rem 0; padding-inline-start: 0.75rem; }
}
```

Do not change the unrelated bottom action bar in this task.

- [ ] **Step 4: Run every automated gate**

Run from the repository root unless a working directory is noted:

```powershell
uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests -q
```

Run in `frontend`:

```powershell
npm.cmd test
npm.cmd run test:browser
npm.cmd run build
```

Expected: all suites pass, the browser gate reports both exact shell sizes and two reloads, and Vite reports zero errors.

- [ ] **Step 5: Verify the actual PDF without touching the live library**

Use a temporary directory and PageMind's isolated test database setup to submit:

`backend/storage/books/cfc22d172d94420cb59e8508451c0298.pdf`

through `/books/upload`. Patch `rag.auto_index_book_background` to an async no-op before submitting so this verification performs no network request and consumes no API quota. Assert the temporary response has 12 sections and Chapter 1 contains:

```text
heading level 2: AI Models: The Landscape for Code Generation
heading level 3: Understanding Model Categories
definition: Speed optimized
heading level 3: Choosing the Right Model for Your Task
unordered list: 2 items
```

Also assert 85,787 total words across stored chapters, media rows remain ordered, and `backend/pagemind.db` retains book ID 6 with its original 12-section record before and after the isolated run.

- [ ] **Step 6: Perform real Chrome visual review**

Using the isolated structured response, inspect phone `390x844` and tablet `820x1180` in real Chrome. Confirm heading hierarchy, list indentation, definition alignment, code scrolling, media ordering, touch annotation controls, and child-hash progress across two reloads. Capture screenshots in a temporary directory only.

- [ ] **Step 7: Update the roadmap with measured evidence**

Use the repository's `update-roadmap` skill. Add one completed structured-content bullet and record exact fresh backend/frontend/browser/build counts. Do not claim inline formatting, existing-book migration, subheading navigation, or complete fixed-layout fidelity.

- [ ] **Step 8: Commit verification and roadmap evidence**

```powershell
git add -- frontend/scripts/reader-mobile-layout.mjs frontend/src/components/Reader/StructuredTextBlock.module.css ROADMAP.md
git diff --cached --check
git commit -m "test: verify structured reader on mobile"
```

- [ ] **Step 9: Run final branch integrity checks**

```powershell
git diff --check bcc4b91..HEAD
git status --short --branch --untracked-files=all
git log --oneline --decorate -10
git stash list --date=iso
```

Expected: feature commits contain only intended files, no staged changes remain, the pre-existing stash is unchanged, and unrelated `main` history has not been rewritten.
