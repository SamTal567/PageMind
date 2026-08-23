# PDF Media Parser Design

## Summary

PageMind will extend its existing text-first PyMuPDF parser to extract and render meaningful images and tables from text-based PDFs. The feature will preserve the current chapter text, paragraph hashes, highlighting, annotation, RAG, RSVP, and reading-progress behavior. Scanned or image-only PDFs and OCR are out of scope.

The implementation favors reliability over semantic reconstruction. Ordinary images are extracted as PNG files. Tables are detected with PyMuPDF and rendered as exact PNG crops rather than rebuilt as HTML. The reader displays both types as media blocks in chapter order.

## Goals

- Render meaningful PDF images and tables inside the reflow reader.
- Preserve the visual fidelity of tables, including merged cells and complex formatting.
- Keep all existing paragraph-based features backward compatible.
- Ensure media extraction failure never prevents text import.
- Prevent asynchronous media loading from changing the reader's scroll position.
- Support both new uploads and the existing reparse endpoint.
- Isolate the work on the `feat/pdf-media-parser` branch.

## Non-Goals

- OCR for scanned or image-only PDFs.
- Selectable or editable HTML tables.
- Reproducing the complete fixed-layout PDF page.
- Extracting background textures, repeated logos, headers, footers, or tiny ornaments.
- AI-generated captions or image descriptions.
- Re-enabling the paused Scene Visualizer or Character Wiki.

## Selected Approach

Use a crop-first media pipeline built on PyMuPDF:

1. Continue running the current three-tier chapter and paragraph parser.
2. During the existing per-page scan, collect meaningful raster image blocks.
3. Detect tables with PyMuPDF's native table finder and render each detected bounding box at 2x resolution to a PNG.
4. Remove ordinary image candidates that substantially overlap a detected table so the same content is not shown twice.
5. Filter obvious decorations with conservative geometry, page-edge, repetition, and content-hash checks.
6. Associate each accepted media item with its source page and chapter.
7. Place media after the text extracted from the same source page. Preserve page order and vertical order among media on that page.

This placement is deliberately page-granular. Exact line-level anchoring would require rewriting the mature paragraph segmentation pipeline and could invalidate paragraph hashes, annotations, highlights, RAG references, and saved reading positions. Page-granular placement provides deterministic ordering with much lower regression risk.

When a page contains more than one chapter, assign a media item to the nearest chapter heading above its bounding box. If there is no preceding heading on that page, assign it to the chapter active at the start of the page. Compute `after_para_index` from the cumulative paragraphs contributed by that source page; this records a stable page boundary without changing paragraph text or hashes.

## Data Model

Add a `chapter_media` table:

| Column | Type | Purpose |
| --- | --- | --- |
| `id` | INTEGER PRIMARY KEY | Stable media record ID |
| `book_id` | INTEGER NOT NULL | Parent book with cascading deletion |
| `chapter_id` | INTEGER NOT NULL | Parent chapter with cascading deletion |
| `media_type` | TEXT NOT NULL | `image` or `table` |
| `source_page` | INTEGER NOT NULL | One-based PDF page number |
| `page_order` | INTEGER NOT NULL | Stable order among media on the page |
| `after_para_index` | INTEGER NOT NULL | Paragraph index after which the block appears; `-1` means before chapter text |
| `bbox_json` | TEXT NOT NULL | Original PDF bounding box `[x0, y0, x1, y1]` |
| `file_path` | TEXT NOT NULL | Server-side PNG path |
| `width` | INTEGER NOT NULL | Stored PNG pixel width |
| `height` | INTEGER NOT NULL | Stored PNG pixel height |
| `caption` | TEXT | Nearby caption when conservatively detected |
| `content_hash` | TEXT NOT NULL | Deduplication and stable identity |

Add indexes for `(book_id, chapter_id, after_para_index, page_order)` and `(book_id, content_hash)`.

Extracted files live under `storage/pdf-media/<book-id>/`. This keeps source-PDF media separate from AI-generated images in `storage/images/`. A dedicated static mount exposes only this directory, and API responses return server URLs rather than filesystem paths.

## Parser Contract

Keep `extract_chapters(pdf_path)` compatible for current callers while enriching each returned chapter with an optional `media` list. Each media item contains:

```json
{
  "media_type": "image",
  "source_page": 12,
  "page_order": 0,
  "after_para_index": 8,
  "bbox": [72.0, 210.0, 540.0, 490.0],
  "temporary_file_path": "...",
  "width": 936,
  "height": 560,
  "caption": "Figure 2. Example architecture",
  "content_hash": "..."
}
```

The persisted chapter `text_content` and the `paragraphs` table remain text-only. Media paths are finalized only after a book ID exists. Temporary extraction output is removed on upload failure.

Media filters must be conservative and deterministic:

- Reject blocks below minimum width, height, or page-area thresholds.
- Reject blocks wholly inside header/footer edge bands unless they occupy a substantial part of the page.
- Reject repeated identical content hashes used on multiple pages, except substantial figures.
- Reject an image when most of its bounding box overlaps an accepted table.
- Preserve a candidate when uncertain; loss of meaningful content is worse than an occasional decorative image.

Caption detection may attach only short nearby text beginning with common labels such as `Figure`, `Fig.`, `Table`, `Chart`, or `Diagram`. Other nearby prose remains a normal paragraph.

## Persistence and Lifecycle

Upload flow:

1. Save the source PDF under its server-generated filename.
2. Parse chapters, paragraphs, and temporary media.
3. Insert the book and chapters.
4. Move accepted media into `storage/pdf-media/<book-id>/` with generated filenames.
5. Insert paragraph and media records.
6. Schedule RAG indexing as before.

Reparse flow replaces chapters, paragraphs, and extracted media for the book. It first prepares new parser output, then replaces database records and the book media directory. If parsing fails before replacement, existing reader content remains intact. Book deletion removes database records through cascading foreign keys and removes the corresponding media directory.

Filesystem cleanup is best-effort and logged. Database correctness does not depend on cleanup succeeding.

## API Contract

The existing chapter text endpoint remains backward compatible and adds `content_blocks`:

```json
{
  "text_content": "...",
  "paragraphs": [
    {"index": 0, "para_hash": "abc12345", "text": "..."}
  ],
  "content_blocks": [
    {"type": "paragraph", "index": 0, "para_hash": "abc12345", "text": "..."},
    {
      "type": "table",
      "id": 41,
      "source_page": 12,
      "url": "/pdf-media/7/table-p12-0.png",
      "width": 936,
      "height": 560,
      "caption": "Table 3. Results"
    }
  ]
}
```

For books parsed before this feature, `content_blocks` is synthesized from `paragraphs`. Existing clients can continue ignoring the new field.

## Reader Behavior

The chapter-data hook passes `content_blocks` through when present and synthesizes paragraph blocks otherwise. `ReaderContent` virtualizes the mixed block list instead of only paragraphs.

Paragraph blocks keep the current `AnnotatedParagraph`, highlight, annotation, and selection behavior. Media blocks use a focused `PdfMediaBlock` component with:

- A semantic `<figure>` wrapper and optional `<figcaption>`.
- `loading="lazy"` and descriptive fallback alt text such as `Table from PDF page 12`.
- A reserved aspect-ratio box derived from stored dimensions.
- Responsive width capped by the reader column and no content cropping.
- A non-intrusive error state if a media URL fails.
- No call that remeasures or scrolls the virtualizer after image load.

Tables and wider diagrams may expand modestly beyond the text measure on large screens while remaining within the viewport on mobile.

The paused Scene Visualizer stays disabled and separate from extracted PDF media.

## Error Handling

- Catch media extraction errors per page and continue text extraction.
- Catch individual image decode/write failures and skip only that image.
- Treat unavailable or failed table detection as zero tables on that page.
- Reject unsafe filesystem paths and generate all filenames server-side.
- Return text-only chapter data if media records or files are missing.
- Log book ID, page number, media type, and exception details without exposing local paths in API errors.
- Never reject a valid text-based upload solely because media extraction failed.

## Testing and Verification

Create deterministic PDFs with PyMuPDF in test fixtures; no external files or network are required.

Backend tests cover:

- Extraction of one meaningful embedded image.
- Detection and 2x rendering of one ruled table.
- Filtering of tiny and repeated decorative images.
- Deduplication when an image overlaps a detected table.
- Stable page and vertical ordering.
- Graceful text-only results when media extraction raises on one page.
- Database insertion, listing, cascading deletion, and reparse replacement.
- Backward-compatible chapter API fields and ordered `content_blocks`.
- Server-generated media paths that remain inside the configured media root.

Frontend verification covers:

- A pure normalization test for paragraph-only and mixed `content_blocks` responses.
- A production build with the mixed virtualized reader.
- Manual reader inspection using the deterministic fixture PDF at desktop and mobile widths.
- Confirmation that image load does not change the saved virtualizer index or jump the chapter.
- Broken-media URL fallback and accessible figure labels.

All pre-existing backend tests must continue to pass.

## Compatibility and Migration

Database initialization uses `CREATE TABLE IF NOT EXISTS`, matching the project's existing migration style. No existing table or column changes are required. Old books remain readable immediately as paragraph-only content and gain media after using the existing reparse endpoint.

The minimum supported PyMuPDF version will be pinned to a release that provides `Page.find_tables`. No additional PDF parsing library is introduced.

## Acceptance Criteria

- Uploading a text-based PDF containing a figure displays the figure in the corresponding chapter.
- Uploading a text-based PDF containing a ruled table displays a faithful table crop.
- Text import succeeds even if all media extraction fails.
- Existing books and paragraph-only API consumers continue working.
- Highlights, annotations, RAG, RSVP, and reading progress retain their current paragraph identities and behavior.
- Reparse replaces stale extracted media without leaving duplicate database records.
- Deleting a book removes its extracted media records and performs best-effort file cleanup.
- Media loading does not cause the reader to jump.
- Backend tests and the frontend production build pass.
