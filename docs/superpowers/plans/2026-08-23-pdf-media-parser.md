# PDF Media Parser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract meaningful images and faithful table crops from text-based PDFs and render them safely in PageMind's virtualized reflow reader.

**Architecture:** A focused backend media extractor uses PyMuPDF for raster image blocks and native table detection, while the existing parser keeps ownership of chapter text and stable paragraph hashes. Media metadata is stored in a separate SQLite table and exposed as backward-compatible mixed `content_blocks`; the React reader virtualizes paragraph and media blocks with reserved aspect-ratio space.

**Tech Stack:** Python 3.12, PyMuPDF 1.28.x, FastAPI, aiosqlite/SQLite, pytest, React 18, TanStack Virtual, CSS Modules, Node test runner.

**Spec:** `docs/superpowers/specs/2026-08-23-pdf-media-parser-design.md`

## Global Constraints

- Work only on branch `feat/pdf-media-parser`.
- Support text-based PDFs only; do not add OCR.
- Render tables as exact PNG crops, not HTML.
- Preserve existing `text_content`, paragraph hashes, highlights, annotations, RAG, RSVP, and progress behavior.
- Media extraction failures must never reject an otherwise valid text upload.
- Keep the paused Scene Visualizer and Character Wiki disabled.
- Generate all media filenames server-side and keep resolved paths inside the configured media root.
- Do not add another PDF parsing dependency.

## File Map

- Create `backend/pdf_media.py`: page media extraction, table crops, filtering, hashing, and path validation.
- Modify `backend/parser.py`: collect page media, map it to chapters, and calculate page-granular paragraph anchors.
- Modify `backend/requirements.txt`: pin a PyMuPDF range with reliable `Page.find_tables()` support.
- Create `backend/tests/test_pdf_media.py`: deterministic parser/media unit tests.
- Modify `backend/db.py`: `chapter_media` schema and CRUD.
- Create `backend/services/pdf_media_service.py`: finalize temporary files and clean book media directories.
- Modify `backend/main.py`: storage mount, upload/reparse/delete lifecycle, and mixed chapter response.
- Modify `backend/models.py`: typed paragraph/media content blocks.
- Modify `backend/tests/test_api.py`: media path, API compatibility, ordering, and lifecycle integration tests.
- Create `frontend/src/utils/chapterContent.js`: backward-compatible content-block normalization.
- Create `frontend/src/utils/chapterContent.test.js`: Node unit tests without a new test dependency.
- Create `frontend/src/components/Reader/PdfMediaBlock.jsx`: semantic figure renderer and failure fallback.
- Create `frontend/src/components/Reader/PdfMediaBlock.module.css`: responsive figure/table styles.
- Modify `frontend/src/hooks/useChapterData.js`: expose normalized blocks.
- Modify `frontend/src/components/Reader/ReaderContent.jsx`: virtualize mixed blocks.
- Modify `frontend/package.json`: add the Node test command.
- Modify `.gitignore`: ignore extracted PDF media directories while preserving optional `.gitkeep` files.
- Modify `ROADMAP.md`: record completion only after all verification passes.

---

### Task 1: Extract and Filter Page Media

**Files:**
- Create: `backend/pdf_media.py`
- Create: `backend/tests/test_pdf_media.py`
- Modify: `backend/requirements.txt`

**Interfaces:**
- Produces: `extract_page_media(page: fitz.Page, page_number: int, output_dir: Path) -> list[dict]`
- Produces: `safe_media_path(root: Path, filename: str) -> Path`
- Media dict keys: `media_type`, `source_page`, `page_order`, `bbox`, `temporary_file_path`, `width`, `height`, `caption`, `content_hash`

- [ ] **Step 1: Pin the supported PyMuPDF range**

Change `backend/requirements.txt` from `pymupdf` to:

```text
pymupdf>=1.28.2,<1.29
```

This avoids the documented missing-`find_tables` regression fixed after 1.27.2 and uses the 1.28.2 zero-cell table fix.

- [ ] **Step 2: Write deterministic failing extraction tests**

Add helpers that create PDFs entirely with PyMuPDF:

```python
def make_media_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 72), "Chapter 1", fontsize=20)
    page.insert_text((72, 110), "Opening paragraph with enough text for parsing.", fontsize=12)

    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)
    page.insert_image(fitz.Rect(100, 150, 500, 383), pixmap=pix)

    x0, y0, cell_w, cell_h = 100, 430, 130, 34
    for row in range(4):
        page.draw_line((x0, y0 + row * cell_h), (x0 + 3 * cell_w, y0 + row * cell_h))
    for col in range(4):
        page.draw_line((x0 + col * cell_w, y0), (x0 + col * cell_w, y0 + 3 * cell_h))
    page.insert_text((x0 + 8, y0 + 22), "Metric", fontsize=10)
    page.insert_text((x0 + cell_w + 8, y0 + 22), "A", fontsize=10)
    page.insert_text((x0 + 2 * cell_w + 8, y0 + 22), "B", fontsize=10)
    doc.save(path)
```

Add tests with concrete assertions:

```python
def test_extracts_meaningful_image_as_png(tmp_path):
    pdf_path = tmp_path / "image.pdf"
    make_media_pdf(pdf_path)
    with fitz.open(pdf_path) as doc:
        items = extract_page_media(doc[0], 1, tmp_path / "out")
    image = next(item for item in items if item["media_type"] == "image")
    assert Path(image["temporary_file_path"]).read_bytes().startswith(b"\x89PNG")
    assert image["width"] > 0 and image["height"] > 0

def test_detects_table_and_renders_two_x_crop(tmp_path):
    pdf_path = tmp_path / "table.pdf"
    make_media_pdf(pdf_path)
    with fitz.open(pdf_path) as doc:
        items = extract_page_media(doc[0], 1, tmp_path / "out")
    table = next(item for item in items if item["media_type"] == "table")
    x0, y0, x1, y1 = table["bbox"]
    assert table["width"] == pytest.approx((x1 - x0) * 2, abs=2)
    assert table["height"] == pytest.approx((y1 - y0) * 2, abs=2)

def test_identical_images_have_same_content_hash(tmp_path):
    pdf_path = tmp_path / "repeated.pdf"
    make_two_page_repeated_image_pdf(pdf_path)
    with fitz.open(pdf_path) as doc:
        first = next(i for i in extract_page_media(doc[0], 1, tmp_path / "one") if i["media_type"] == "image")
        second = next(i for i in extract_page_media(doc[1], 2, tmp_path / "two") if i["media_type"] == "image")
    assert first["content_hash"] == second["content_hash"]

def test_table_overlap_wins_over_image_candidate(tmp_path):
    pdf_path = tmp_path / "overlap.pdf"
    make_table_with_embedded_image_pdf(pdf_path)
    with fitz.open(pdf_path) as doc:
        items = extract_page_media(doc[0], 1, tmp_path / "out")
    assert [item["media_type"] for item in items].count("table") == 1
    assert [item["media_type"] for item in items].count("image") == 0

def test_safe_media_path_rejects_escape(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        safe_media_path(tmp_path, "../escape.png")

def test_page_failure_returns_empty_media_without_raising(tmp_path):
    class BrokenPage:
        rect = fitz.Rect(0, 0, 612, 792)
        def find_tables(self):
            raise RuntimeError("broken page")
    assert extract_page_media(BrokenPage(), 1, tmp_path / "out") == []
```

Assert on real PNG signatures, stored dimensions, page ordering, bounding boxes, and containment under `tmp_path`; do not mock successful PyMuPDF extraction.

- [ ] **Step 3: Run the tests and verify RED**

Run:

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_pdf_media.py -v
```

Expected: collection fails because `pdf_media` does not exist.

- [ ] **Step 4: Implement minimal page extraction**

Create `backend/pdf_media.py` with these focused helpers:

```python
MIN_WIDTH_PT = 48.0
MIN_HEIGHT_PT = 32.0
MIN_PAGE_AREA_RATIO = 0.005
TABLE_SCALE = 2.0

def safe_media_path(root: Path, filename: str) -> Path:
    root = root.resolve()
    if Path(filename).name != filename:
        raise ValueError("Media path escapes configured root")
    candidate = (root / filename).resolve()
    if candidate.parent != root:
        raise ValueError("Media path escapes configured root")
    return candidate

def bbox_overlap_ratio(inner: fitz.Rect, outer: fitz.Rect) -> float:
    intersection = inner & outer
    return 0.0 if inner.get_area() <= 0 else intersection.get_area() / inner.get_area()

def extract_page_media(page, page_number: int, output_dir: Path) -> list[dict]:
    """Return accepted table/image PNG metadata; return [] on page-level failure."""
```

Implementation rules:

- Call `page.find_tables()` inside `try/except`; ignore tables with absent, empty, or invalid bounding boxes.
- Render accepted table rectangles with `page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=rect, alpha=False)`.
- Read image blocks from `page.get_text("dict", sort=True)["blocks"]`; use block bytes when available, otherwise render the block rectangle.
- Normalize every output to PNG and SHA-256 hash its bytes. Document-level repeated-hash filtering happens in Task 2 after all pages are known.
- Reject small/page-edge candidates using the constants above.
- Remove image candidates with at least 80% overlap inside an accepted table rectangle.
- Sort by `(bbox[1], bbox[0], media_type)` and assign `page_order` after filtering.
- Catch and log page-level failures, delete partial output, and return `[]`.

- [ ] **Step 5: Run media tests and verify GREEN**

Run the Task 1 test command. Expected: all tests pass and every generated path stays under pytest's temporary directory.

- [ ] **Step 6: Commit Task 1**

```powershell
git add backend/pdf_media.py backend/tests/test_pdf_media.py backend/requirements.txt
git commit -m "feat: extract PDF images and table crops"
```

---

### Task 2: Attach Media to Chapters Without Changing Paragraph Identity

**Files:**
- Modify: `backend/parser.py`
- Modify: `backend/tests/test_pdf_media.py`

**Interfaces:**
- Consumes: `extract_page_media(page, page_number, output_dir)` from Task 1.
- Produces: `extract_chapters(pdf_path: str, media_output_dir: str | Path | None = None) -> list[dict]`.
- Adds optional chapter key: `media: list[dict]`; each item adds `after_para_index`.

- [ ] **Step 1: Write failing parser integration tests**

Add:

```python
def test_extract_chapters_keeps_text_and_adds_media_anchors(tmp_path):
    pdf_path = tmp_path / "mixed.pdf"
    make_media_pdf(pdf_path)
    baseline = extract_chapters(str(pdf_path))
    enriched = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert [c["text_content"] for c in enriched] == [c["text_content"] for c in baseline]
    assert enriched[0]["media"]
    assert all(item["after_para_index"] >= -1 for item in enriched[0]["media"])

def test_media_after_heading_on_shared_page_uses_new_chapter(tmp_path):
    pdf_path = tmp_path / "shared-page.pdf"
    make_shared_page_chapters_pdf(pdf_path)
    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert len(chapters) == 2
    assert chapters[0].get("media", []) == []
    assert [item["media_type"] for item in chapters[1]["media"]] == ["image"]

def test_media_failure_preserves_text_chapters(tmp_path, monkeypatch):
    pdf_path = tmp_path / "text.pdf"
    make_text_pdf(pdf_path)
    baseline = extract_chapters(str(pdf_path))
    monkeypatch.setattr(parser, "extract_page_media", lambda *args, **kwargs: [])
    enriched = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert [chapter["text_content"] for chapter in enriched] == [chapter["text_content"] for chapter in baseline]

def test_repeated_small_image_is_removed_across_pages(tmp_path):
    pdf_path = tmp_path / "repeated.pdf"
    make_two_page_repeated_image_pdf(pdf_path)
    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert sum(len(chapter.get("media", [])) for chapter in chapters) == 0
```

The shared-page fixture must place a second chapter heading above an image on the same page and assert that the image belongs to chapter 2.

- [ ] **Step 2: Run focused tests and verify RED**

Run:

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_pdf_media.py -k "chapters or shared_page or preserves_text" -v
```

Expected: failure because `extract_chapters` does not accept `media_output_dir` or return `media`.

- [ ] **Step 3: Add page-boundary bookkeeping to the parser**

Implement the optional parameter without changing default text behavior:

```python
def extract_chapters(
    pdf_path: str,
    media_output_dir: str | Path | None = None,
) -> List[Dict[str, Any]]:
```

During the existing cached page scan, collect media only when `media_output_dir` is provided. While constructing each chapter, maintain private `_page_end_offsets: dict[int, int]` and `_heading_positions: dict[int, list[tuple[float, int]]]`. After chapter cleanup:

```python
paragraphs = extract_paragraphs(chapter["text_content"])
page_prefix = chapter["text_content"][:page_end_offset]
after_para_index = len(extract_paragraphs(page_prefix)) - 1
```

Assign media below a heading to the nearest preceding chapter heading on that page; otherwise use the chapter active at page start. Strip all private bookkeeping keys before returning. If the parser enters Tier 3 fallback, assign media by the fallback chapter's estimated page range and anchor it after the final paragraph contributed by that page.

- [ ] **Step 4: Verify parser tests and the existing text parser behavior**

Run:

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_pdf_media.py -v
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_api.py -v
```

Expected: media tests pass and all pre-existing API tests remain green.

- [ ] **Step 5: Commit Task 2**

```powershell
git add backend/parser.py backend/tests/test_pdf_media.py
git commit -m "feat: anchor PDF media to parsed chapters"
```

---

### Task 3: Persist Media and Manage Its Filesystem Lifecycle

**Files:**
- Modify: `backend/db.py`
- Create: `backend/services/pdf_media_service.py`
- Modify: `backend/tests/test_api.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `insert_chapter_media(db, book_id: int, chapter_id: int, media: list[dict]) -> None`.
- Produces: `list_chapter_media(db, book_id: int, chapter_id: int) -> list[dict]`.
- Produces: `finalize_book_media(media_root: Path, book_id: int, chapter_rows: list, chapters: list, temp_root: Path) -> list[tuple[int, list[dict]]]`.
- Produces: `remove_book_media(media_root: Path, book_id: int) -> None`.

- [ ] **Step 1: Write failing persistence and path tests**

Add async tests using a `make_test_db(tmp_path)` helper that opens a temporary aiosqlite database, applies the production schema, inserts one book and chapter, and returns their IDs:

```python
def test_chapter_media_round_trip_preserves_order(tmp_path):
    async def scenario():
        db, book_id, chapter_id = await make_test_db(tmp_path)
        await database.insert_chapter_media(db, book_id, chapter_id, sample_media_rows())
        rows = await database.list_chapter_media(db, book_id, chapter_id)
        assert [(r["after_para_index"], r["page_order"]) for r in rows] == [(0, 0), (2, 1)]
        await db.close()
    asyncio.run(scenario())

def test_chapter_delete_cascades_media_rows(tmp_path):
    async def scenario():
        db, book_id, chapter_id = await make_test_db(tmp_path)
        await database.insert_chapter_media(db, book_id, chapter_id, sample_media_rows())
        await database.delete_chapters(db, book_id)
        assert await database.list_chapter_media(db, book_id, chapter_id) == []
        await db.close()
    asyncio.run(scenario())

def test_finalize_book_media_moves_only_files_from_temp_root(tmp_path):
    temp_root = tmp_path / "temp"
    media_root = tmp_path / "media"
    source = write_png(temp_root / "candidate.png")
    chapters = [{"media": [{**sample_media(), "temporary_file_path": str(source)}]}]
    finalized = finalize_book_media(media_root, 7, [{"id": 11}], chapters, temp_root=temp_root)
    final_path = Path(finalized[0][1][0]["file_path"])
    assert final_path.is_file()
    assert final_path.parent == (media_root / "7").resolve()

def test_remove_book_media_cannot_escape_media_root(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises((TypeError, ValueError)):
        remove_book_media(tmp_path / "media", "../outside")
    assert outside.is_dir()
```

Rows inserted out of order must list by `after_para_index`, `source_page`, then `page_order`.

- [ ] **Step 2: Run focused tests and verify RED**

Run:

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_api.py -k "chapter_media or finalize_book_media or remove_book_media" -v
```

Expected: failures because the schema and service functions do not exist.

- [ ] **Step 3: Add the schema and CRUD**

Add the `chapter_media` table and indexes from the specification to `init_db()`. Implement insert/list helpers using JSON for the bounding box and generated filenames only. Add `DELETE FROM chapter_media WHERE book_id=?` to `delete_chapters()` before chapter deletion for explicit clarity even though cascade remains enabled.

- [ ] **Step 4: Implement safe file finalization and cleanup**

Create the service with resolved-path guards:

```python
def book_media_dir(media_root: Path, book_id: int) -> Path:
    root = media_root.resolve()
    target = (root / str(int(book_id))).resolve()
    if target.parent != root:
        raise ValueError("Invalid book media directory")
    return target
```

Generate final names such as `image-p12-0-<hash8>.png`. Use `shutil.move` only after validating both source and destination roots. Cleanup may use `shutil.rmtree` only on the validated numeric book directory and must log, not raise, on filesystem errors.

- [ ] **Step 5: Ignore generated media and verify GREEN**

Add:

```gitignore
storage/pdf-media/*
backend/storage/pdf-media/*
!storage/pdf-media/.gitkeep
!backend/storage/pdf-media/.gitkeep
```

Run the focused Task 3 tests, then `git diff --check`.

- [ ] **Step 6: Commit Task 3**

```powershell
git add backend/db.py backend/services/pdf_media_service.py backend/tests/test_api.py .gitignore
git commit -m "feat: persist extracted PDF media"
```

---

### Task 4: Integrate Upload, Reparse, Delete, and the Chapter API

**Files:**
- Modify: `backend/main.py`
- Modify: `backend/models.py`
- Modify: `backend/tests/test_api.py`

**Interfaces:**
- Consumes all Task 2 and Task 3 interfaces.
- Produces static route `/pdf-media/{path:path}` named `pdf_media`.
- Produces `content_blocks: list[ParagraphContentBlock | MediaContentBlock]` on `ChapterTextResponse`.

- [ ] **Step 1: Write failing API contract tests**

Add tests that seed one chapter, two paragraphs, and media anchored after paragraph 0:

```python
def test_chapter_endpoint_returns_backward_compatible_mixed_blocks(client, seeded_media_book):
    book_id = seeded_media_book
    response = client.get(f"/books/{book_id}/chapters/1/text")
    assert response.status_code == 200
    body = response.json()
    assert "text_content" in body
    assert "paragraphs" in body
    assert [block["type"] for block in body["content_blocks"]] == [
        "paragraph", "table", "paragraph"
    ]

def test_old_chapter_without_media_synthesizes_paragraph_blocks(client, seeded_text_book):
    response = client.get(f"/books/{seeded_text_book}/chapters/1/text")
    body = response.json()
    assert response.status_code == 200
    assert all(block["type"] == "paragraph" for block in body["content_blocks"])

def test_upload_survives_media_extraction_failure(client, monkeypatch, text_pdf_bytes):
    monkeypatch.setattr(main.pdf_parser, "extract_page_media", lambda *args, **kwargs: [])
    response = client.post("/books/upload", files={"file": ("book.pdf", text_pdf_bytes, "application/pdf")})
    assert response.status_code == 200
    assert response.json()["chapters_count"] >= 1

def test_reparse_replaces_media_records_and_files(client, seeded_media_book, monkeypatch):
    monkeypatch.setattr(main.pdf_parser, "extract_chapters", fake_reparse_chapters_with_one_media)
    response = client.post(f"/admin/reparse/{seeded_media_book}")
    assert response.status_code == 200
    assert count_media_rows(seeded_media_book) == 1
    assert list_book_media_files(seeded_media_book) == [expected_reparse_filename()]

def test_delete_book_removes_validated_media_directory(client, seeded_media_book):
    media_dir = Path(main.PDF_MEDIA_DIR) / str(seeded_media_book)
    assert media_dir.is_dir()
    response = client.delete(f"/books/{seeded_media_book}")
    assert response.status_code == 200
    assert not media_dir.exists()
```

- [ ] **Step 2: Run the API tests and verify RED**

Run:

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests/test_api.py -k "mixed_blocks or synthesizes or media_extraction or reparse_replaces or media_directory" -v
```

Expected: missing `content_blocks`, static mount, and media lifecycle calls.

- [ ] **Step 3: Add typed response models**

Add models using `Literal` and `Union`:

```python
class ParagraphContentBlock(ParagraphRecord):
    type: Literal["paragraph"] = "paragraph"

class MediaContentBlock(BaseModel):
    type: Literal["image", "table"]
    id: int
    source_page: int
    url: str
    width: int
    height: int
    caption: Optional[str] = None

class ChapterTextResponse(BaseModel):
    chapter_id: int
    number: int
    title: Optional[str] = None
    text_content: str
    paragraphs: list[ParagraphRecord]
    word_count: int
    content_blocks: list[Union[ParagraphContentBlock, MediaContentBlock]] = Field(default_factory=list)
```

Use `Field(default_factory=list)` instead of a mutable list literal in production code.

- [ ] **Step 4: Integrate media storage with app lifecycle**

Add `PDF_MEDIA_DIR = f"{STORAGE_PATH}/pdf-media"`, create it during lifespan, and mount it at `/pdf-media`. In upload and reparse, use `tempfile.TemporaryDirectory(dir=STORAGE_PATH)` and call `extract_chapters(pdf_path, media_output_dir=temp_dir)`. Finalize files only after the book/chapter rows exist, then insert media metadata.

For reparse, fully prepare parser output before deleting current chapters; then replace database rows and the validated book directory. For book deletion, capture the book ID, delete database state, and perform best-effort validated directory cleanup.

- [ ] **Step 5: Build ordered content blocks**

Add a pure helper in `main.py`:

```python
def build_content_blocks(paragraphs: list[dict], media: list[dict], request: Request) -> list[dict]:
    by_anchor: dict[int, list[dict]] = defaultdict(list)
    for item in media:
        by_anchor[item["after_para_index"]].append(item)
    blocks = [to_media_block(item, request) for item in by_anchor.pop(-1, [])]
    for paragraph in paragraphs:
        blocks.append({"type": "paragraph", "index": paragraph["para_index"],
                       "para_hash": paragraph["para_hash"], "text": paragraph["text"]})
        blocks.extend(to_media_block(item, request) for item in by_anchor.pop(paragraph["para_index"], []))
    return blocks
```

Build URLs with `request.url_for("pdf_media", path=f"{book_id}/{filename}")`; never return `file_path`.

- [ ] **Step 6: Verify API and regression tests**

Run all backend tests. Expected: the old response fields remain unchanged and all new lifecycle tests pass.

- [ ] **Step 7: Commit Task 4**

```powershell
git add backend/main.py backend/models.py backend/tests/test_api.py
git commit -m "feat: expose PDF media content blocks"
```

---

### Task 5: Render Mixed Content Blocks in the Reader

**Files:**
- Create: `frontend/src/utils/chapterContent.js`
- Create: `frontend/src/utils/chapterContent.test.js`
- Create: `frontend/src/components/Reader/PdfMediaBlock.jsx`
- Create: `frontend/src/components/Reader/PdfMediaBlock.module.css`
- Modify: `frontend/src/hooks/useChapterData.js`
- Modify: `frontend/src/components/Reader/ReaderContent.jsx`
- Modify: `frontend/package.json`

**Interfaces:**
- Produces: `normalizeContentBlocks(response: object, chapterNum: number) -> Array<ParagraphBlock | MediaBlock>`.
- Produces: `PdfMediaBlock({ block })`.
- `ReaderContent` receives new `chapterBlocks` prop while retaining `chapterParagraphs` fallback during transition.

- [ ] **Step 1: Write failing normalization tests**

Create Node tests:

```javascript
import test from 'node:test'
import assert from 'node:assert/strict'
import { normalizeContentBlocks } from './chapterContent.js'

test('uses mixed content blocks from the API', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [
      { type: 'paragraph', index: 0, para_hash: 'abc', text: 'Hello' },
      { type: 'table', id: 3, source_page: 2, url: 'http://api/media.png', width: 800, height: 400 },
    ],
  }, 1)
  assert.deepEqual(blocks.map((block) => block.type), ['paragraph', 'table'])
})

test('synthesizes paragraph blocks for an old response', () => {
  const blocks = normalizeContentBlocks({ paragraphs: [{ index: 0, para_hash: 'abc', text: 'Hello' }] }, 4)
  assert.deepEqual(blocks, [{ type: 'paragraph', index: 0, para_hash: 'abc', text: 'Hello' }])
})

test('builds stable fallback paragraphs from text', () => {
  const blocks = normalizeContentBlocks({ text_content: 'First.\n\nSecond.' }, 7)
  assert.deepEqual(blocks.map((block) => block.para_hash), ['fallback_7_0', 'fallback_7_1'])
})

test('drops malformed media blocks without dropping paragraphs', () => {
  const blocks = normalizeContentBlocks({ content_blocks: [
    { type: 'image', id: 2, url: '', width: 0, height: 0 },
    { type: 'paragraph', index: 0, para_hash: 'kept', text: 'Keep me' },
  ] }, 1)
  assert.deepEqual(blocks.map((block) => block.para_hash), ['kept'])
})
```

Add `"test": "node --test"` to `frontend/package.json`.

- [ ] **Step 2: Run frontend tests and verify RED**

Run:

```powershell
npm test
```

from `frontend/`. Expected: module-not-found for `chapterContent.js`.

- [ ] **Step 3: Implement minimal normalization**

Accept only paragraph blocks with text and media blocks with `url`, positive `width`, and positive `height`. Preserve API order. If `content_blocks` is absent or empty, fall back to `paragraphs`, then to blank-line-separated `text_content` using hashes `fallback_<chapter>_<index>`.

- [ ] **Step 4: Implement the semantic media component**

Create:

```jsx
export default function PdfMediaBlock({ block }) {
  const [failed, setFailed] = useState(false)
  const label = block.caption || `${block.type === 'table' ? 'Table' : 'Figure'} from PDF page ${block.source_page}`
  return (
    <figure className={`${styles.figure} ${styles[block.type]}`} aria-label={label}>
      <div className={styles.frame} style={{ aspectRatio: `${block.width} / ${block.height}` }}>
        {failed
          ? <div className={styles.error} role="status">This PDF visual could not be loaded.</div>
          : <img src={block.url} alt={label} loading="lazy" onError={() => setFailed(true)} />}
      </div>
      {block.caption && <figcaption>{block.caption}</figcaption>}
    </figure>
  )
}
```

CSS must reserve the aspect ratio, use `object-fit: contain`, cap images to the viewport, and avoid transitions that animate dimensions.

- [ ] **Step 5: Integrate mixed virtualization**

Return `content_blocks: normalizeContentBlocks(res, chapterNum)` from `useChapterData`. Pass it from `Reader/index.jsx` as `chapterBlocks`. In `ReaderContent`, set the virtualizer count to normalized blocks and branch per item type. Paragraph rendering remains exactly inside `AnnotatedParagraph`; media renders `PdfMediaBlock` outside it.

Use stored dimensions in `estimateSize`:

```javascript
estimateSize: (index) => {
  const block = blocksToRender[index]
  if (block.type === 'paragraph') return 150
  const ratio = block.height / block.width
  return Math.min(700, Math.max(160, 720 * ratio)) + 48
}
```

Do not add an image `onLoad` handler and do not call `virtualizer.measure()` after media loads.

- [ ] **Step 6: Verify tests and build**

Run from `frontend/`:

```powershell
npm test
npm run build
```

Expected: all Node tests pass and Vite completes with zero errors.

- [ ] **Step 7: Commit Task 5**

```powershell
git add frontend/src/utils frontend/src/components/Reader/PdfMediaBlock.jsx frontend/src/components/Reader/PdfMediaBlock.module.css frontend/src/hooks/useChapterData.js frontend/src/components/Reader/ReaderContent.jsx frontend/src/components/Reader/index.jsx frontend/package.json
git commit -m "feat: render PDF images and tables in reader"
```

---

### Task 6: End-to-End Verification and Roadmap Update

**Files:**
- Modify: `ROADMAP.md`
- Modify: `backend/tests/test_pdf_media.py` only if the fixture needs a verified regression case.

**Interfaces:**
- No new production interfaces.
- Verifies the complete upload-to-reader contract.

- [ ] **Step 1: Run the complete automated suite**

```powershell
uv run --with pytest --with-requirements backend/requirements.txt pytest backend/tests -v
```

Then from `frontend/`:

```powershell
npm test
npm run build
```

Expected: all backend and frontend tests pass; Vite reports zero build errors.

- [ ] **Step 2: Run static checks**

```powershell
git diff --check
git status --short
```

Expected: no whitespace errors and only intentional tracked changes.

- [ ] **Step 3: Visually verify the deterministic fixture**

Start the backend and frontend with their existing development commands. Upload the generated fixture PDF and inspect the reader at desktop and mobile widths. Confirm:

- the figure and table are legible and in the correct chapter;
- the table is not duplicated as an image;
- captions do not consume unrelated prose;
- scrolling does not jump when images load;
- a forced broken media URL shows the quiet fallback;
- highlights and annotations still attach to the same paragraph hashes.

- [ ] **Step 4: Update the roadmap using the project skill**

After verification succeeds, use the `update-roadmap` skill and mark the native PDF image/table parser complete. Record the test totals and note that OCR and semantic HTML tables remain out of scope.

- [ ] **Step 5: Commit verification documentation**

```powershell
git add ROADMAP.md backend/tests/test_pdf_media.py
git commit -m "docs: record PDF media parser completion"
```

- [ ] **Step 6: Perform completion verification**

Use `superpowers:verification-before-completion`, rerun the commands it requires, and report the exact passing test/build results without claiming success from stale output.
