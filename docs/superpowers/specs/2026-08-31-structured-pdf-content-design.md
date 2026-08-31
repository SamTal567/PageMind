# Structured PDF Content Design

## Summary

PageMind will preserve the semantic structure inside chapters when importing new text-based PDFs. The reflow reader will distinguish internal headings, paragraphs, lists, definitions, quotations, code, and scene breaks while remaining responsive on phones and tablets.

The implementation extends the existing paragraph pipeline instead of introducing a second content store. Existing books remain paragraph-only, existing API fields remain available, and uncertain layout is imported as ordinary paragraphs rather than being discarded or assigned an unreliable style.

## Goals

- Preserve meaningful hierarchy and grouping inside newly uploaded PDF chapters.
- Render that structure as accessible, responsive HTML in the reflow reader.
- Keep text order, wording, paragraph hashes, media placement, annotations, highlights, RAG indexing, RSVP, and reading progress compatible.
- Use deterministic PyMuPDF signals already available in the source PDF.
- Fall back to plain paragraphs whenever a semantic classification is uncertain.
- Avoid changing existing stored books or their current reading experience.

## Non-Goals

- Reproducing fixed PDF page geometry, fonts, colors, columns, or exact spacing.
- Preserving inline bold, italic, underline, or links inside ordinary paragraphs in the first version.
- Adding subheadings to the chapter sidebar or providing intra-chapter navigation.
- Automatically upgrading existing books.
- Applying structured parsing through the existing Reparse action.
- OCR for scanned or image-only PDFs.
- Perfect reconstruction of complex magazine, academic, or multi-column layouts.
- Using AI or a network service to classify layout.

## Selected Approach

Extend the existing `paragraphs` records with additive semantic metadata. Every textual unit remains addressable by `para_index` and `para_hash`, while its block type tells the API and reader how to represent it.

This is preferred over a separate content-block table because PageMind already connects paragraphs to highlights, annotations, RAG embeddings, visual generation, media anchors, and saved reading positions. Keeping one ordered text sequence avoids duplicate identities and synchronization logic. It is preferred over generated HTML or Markdown because typed records are safer to validate, easier to render accessibly, and compatible with current annotation behavior.

Structured parsing is opt-in at the parser boundary. New uploads enable it. Existing Reparse calls keep the current plain-paragraph path, so stored books are not silently transformed.

## Semantic Block Model

The ordered text sequence supports these block types:

| Block type | Meaning | Additional metadata |
| --- | --- | --- |
| `paragraph` | Ordinary prose | Source page |
| `heading` | Heading inside a chapter | Level `2` or `3` |
| `list_item` | One bullet or numbered item | List kind, nesting level, original marker |
| `definition` | Short term followed by its explanation | Term label |
| `quote` | Indented or explicitly styled quotation | None |
| `code` | Monospaced preformatted content | Optional language remains out of scope |
| `scene_break` | Deliberate visual section break | None |

The chapter title remains a separate chapter field and renders as the only `<h1>`. Internal headings render as `<h2>` or `<h3>`. Deeper PDF heading levels collapse to `<h3>` in the first version so the reader does not create a misleading or overly fragmented hierarchy.

Each stored text block has a sequential `para_index`, deterministic `para_hash`, visible `text`, and one-based `source_page`. A definition stores its short term in `label` and its explanation in `text`. A code block preserves intentional newline characters; other block text is normalized to readable reflow text.

Hashes continue to derive from normalized visible text rather than semantic type. A classification adjustment therefore does not change identity when the underlying words remain the same. For a definition, the visible term and explanation both participate in the hash.

## Database Changes

Add nullable or defaulted columns to `paragraphs` using the project's existing idempotent SQLite migration pattern:

| Column | Type | Default | Purpose |
| --- | --- | --- | --- |
| `block_type` | TEXT NOT NULL | `paragraph` | Semantic text-block type |
| `block_level` | INTEGER | null | Heading or list nesting level |
| `list_kind` | TEXT | null | `unordered` or `ordered` |
| `list_marker` | TEXT | null | Original bullet or number marker |
| `label` | TEXT | null | Definition term |
| `source_page` | INTEGER | null | One-based PDF page |

Existing rows receive `block_type = 'paragraph'`; all other new fields remain null. No existing table or column is removed. The current `para_index` remains the canonical text ordering and the current `after_para_index` media anchor continues to refer to that sequence.

## Parser Data Flow

### Page analysis

The existing PyMuPDF page pre-scan will retain richer line information in its page cache: text, bounding box, maximum font size, font family, font flags, and source page. Existing chapter-boundary logic can continue consuming its current line representation.

The structured path classifies lines after header/footer filtering and drop-cap repair but before they are flattened into `text_content`. It uses signals in this order:

1. Exact normalized matches to PDF bookmark titles provide the strongest heading evidence and map bookmark depth beneath the chapter to heading level 2 or 3.
2. Page- or book-level font-size clusters, vertical whitespace, line length, and body-font ratio identify headings missing from bookmarks.
3. Explicit bullet or numbering markers plus hanging indentation identify list items and continuation lines.
4. A short emphasized term followed by consistently indented prose identifies a definition entry.
5. A monospaced font and preserved line indentation identify code.
6. Consistent quotation indentation or an explicit quotation style identifies a quote.
7. Existing ornament detection identifies scene breaks.
8. Anything not confidently classified becomes paragraph content.

Font names are treated as evidence, not as hard-coded publisher-specific values. For example, a monospaced family supports code detection, but the parser does not depend on one exact font name.

### Line grouping

Wrapped body lines merge into one paragraph using the existing indentation and vertical-gap rules. Wrapped list lines merge into their initiating item while preserving the marker separately. Adjacent code lines remain newline-delimited. Definition descriptions merge until the next term, heading, list item, or ordinary paragraph boundary.

Soft line-break hyphenation may be joined only when the source line ends in a recognized hyphenation character and the following line begins like a word continuation. Literal hyphens, list markers, and code are never rewritten by this rule.

### Chapter output

`extract_chapters()` remains text-compatible and accepts an explicit structured-text option. Each structured chapter contains its existing fields plus an internal ordered block list. `text_content` is derived from the visible text of those blocks so AI features and existing clients still receive complete chapter text.

New upload flow enables structured text. Reparse flow does not enable it. A structured-classification failure on one page falls back to the current plain paragraph extraction for that page and never rejects an otherwise valid text upload.

## Upload and Persistence

The new-upload transaction remains:

1. Save the source PDF using the server-generated path.
2. Extract chapter boundaries, structured text blocks, and optional media.
3. Insert the book and chapters.
4. Insert every ordered text block into `paragraphs` with semantic metadata.
5. Finalize and insert media using the corresponding text-block index as `after_para_index`.
6. Schedule RAG indexing over the stored visible text as before.

Database insertion must be all-or-nothing for book, chapter, and text records. Optional media failure remains isolated from text import according to the existing PDF-media lifecycle rules.

Existing books are untouched by database initialization beyond receiving safe column defaults. They continue to return and render ordinary paragraph blocks. Re-uploading a PDF creates a new structured book record; PageMind does not silently replace an existing book.

## API Contract

The existing `text_content` and `paragraphs` response fields remain. Paragraph records gain additive semantic fields with defaults suitable for older data.

The existing `content_blocks` sequence gains typed text blocks alongside current image and table blocks. Representative blocks are:

```json
{"type":"heading","index":4,"para_hash":"ab12cd34","text":"Understanding Model Categories","level":3,"source_page":39}
```

```json
{"type":"list","items":[{"index":9,"para_hash":"ef56ab78","kind":"unordered","level":0,"marker":"\u2022","text":"For rapid prototyping..."}]}
```

```json
{"type":"definition","index":7,"para_hash":"90ab12cd","label":"Speed optimized","text":"These prioritize quick responses...","source_page":39}
```

Consecutive `list_item` rows are grouped into a `list` response block. Each item carries its own kind and nesting level so the reader can construct accessible nested lists. A media block or different text type ends the group, preserving exact reader order. Each list item retains its own index and hash so progress, highlighting, and annotations can address it independently.

Existing paragraph-only responses remain valid. The frontend normalizer treats absent semantic fields as `paragraph` and retains its current raw-text fallback.

## Reader Behavior

The reflow reader maps typed blocks to semantic HTML:

- Chapter title: `<h1>`
- Internal headings: `<h2>` and `<h3>`
- Paragraphs: `<p>`
- Lists: `<ul>` or `<ol>` containing `<li>`
- Definitions: `<dl>` containing `<dt>` and `<dd>`
- Quotes: `<blockquote>`
- Code: `<pre><code>`
- Scene breaks: an accessible thematic break

Paragraphs, list items, definition explanations, quotes, and code remain individually addressable through their hashes. The existing annotation wrapper and highlight transformation continue around each annotatable unit. Headings and scene breaks participate in reading order and progress but do not expose annotation controls in the first version.

The virtualizer uses stable block keys. Every child hash maps to its containing compound list block. After restoring the compound block, the reader positions the matching child item within it. When saving progress, it checks the rendered child bounds and records the first visible item hash. Media remains interleaved at its stored anchor and splits a list group when it occurs between list items.

Responsive behavior:

- Text and heading sizes use the existing reader settings with restrained responsive scaling.
- Lists and definitions reduce indentation on narrow screens without losing hierarchy.
- Long code lines scroll horizontally inside the code block and never widen the page.
- Media remains bounded by the viewport according to the PDF-media design.
- No horizontal page-level scrolling is introduced at phone or tablet widths.
- Touch annotation behavior remains available for annotatable blocks.

Subheadings are visible only in the chapter reading flow. The chapter sidebar continues to list chapters only.

## Error Handling and Conservative Classification

- Catch structured extraction errors per page and fall back to ordinary paragraphs for that page.
- Never omit text because its block type is uncertain.
- Require multiple supporting signals for non-bookmarked headings, definitions, quotes, and code.
- Treat a marker as a list only when indentation and neighboring layout support it; prose beginning with a dash or number remains prose.
- Preserve code whitespace and bypass prose dehyphenation inside code blocks.
- Reject invalid semantic metadata at the API model boundary and fall back to paragraph rendering on the client.
- Keep media extraction and persistence as separate optional failure boundaries.
- Log source page and classification stage without logging document text or secrets.

## Testing and Verification

No network access or new dependency is required. Deterministic PyMuPDF fixtures will provide explicit fonts, positions, bookmark levels, list markers, and indentation.

Backend tests cover:

- Bookmark-backed heading levels beneath a chapter.
- Font-backed headings when bookmarks are absent.
- Ordinary paragraphs and wrapped-line joining.
- Unordered and ordered lists, continuation lines, and nesting.
- Prose beginning with a dash or number that must not become a list.
- Definition terms with indented explanations.
- Conservative quote and monospaced code detection.
- Code newline and indentation preservation.
- Scene-break preservation.
- Source-page metadata and deterministic hashes.
- Complete visible text in legacy `text_content`.
- Additive database migration and paragraph defaults for existing rows.
- New upload enabling structured parsing while Reparse retains legacy parsing.
- API grouping of list items and ordering around image/table blocks.
- Page-level fallback when structured classification raises.
- Existing parser, media, lifecycle, and API suites remaining green.

Frontend tests cover:

- Normalization of each typed block and paragraph-only fallback.
- Stable keys and reading-position resolution for headings and grouped lists.
- Correct ordering around images and tables.
- Rejection or paragraph fallback for malformed semantic blocks.
- Existing highlight and annotation behavior for paragraph and list-item hashes.
- Production build with no new warnings attributable to the feature.

Manual verification uses a newly uploaded copy of `Beyond Vibe Coding` without modifying its current database record. Chapter 1 must show:

- `AI Models: The Landscape for Code Generation` as a major internal heading.
- `Understanding Model Categories` and `Choosing the Right Model for Your Task` as subordinate headings.
- `Speed optimized` and the adjacent entries as definition-style content.
- The two `Choosing the Right Model for Your Task` bullets as a semantic list.

Verify the reader in real Chrome at a phone viewport of 390 by 844 and a tablet viewport of 820 by 1180. Check text order, indentation, code overflow, touch annotations, media order, and reading-position stability across two reloads.

## Compatibility

- Existing books remain paragraph-only and visually unchanged.
- Existing Reparse behavior remains paragraph-only.
- Existing API consumers can ignore new fields and block variants.
- Existing text, hash, annotation, highlight, RAG, RSVP, and media contracts remain available.
- No new PDF or frontend dependency is introduced.
- Scanned, image-only, and complex fixed-layout documents remain best-effort or unsupported as stated in the non-goals.

## Acceptance Criteria

- A newly uploaded structured PDF renders internal headings, paragraphs, lists, definitions, quotes, code, and scene breaks in source order.
- The actual verification book renders the specified Chapter 1 hierarchy, definitions, and bullets correctly.
- Uncertain structure becomes ordinary prose without lost or reordered text.
- Existing books and the Reparse endpoint preserve their current paragraph-only behavior.
- Existing PDF images and tables remain in correct reading order.
- Highlights, annotations, RAG, RSVP, and reading progress retain stable text-block identities.
- The reader has no page-level horizontal overflow at the phone and tablet verification sizes.
- All backend and frontend automated tests pass, the frontend production build succeeds, and real-Chrome verification passes.
