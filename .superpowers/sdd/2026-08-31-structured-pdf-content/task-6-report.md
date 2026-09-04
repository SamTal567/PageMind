# Task 6 Report: Phone, Tablet, and Actual-Book Verification

Status: complete for the authorized automated scope on September 4, 2026. No manual Chrome UI review was performed, as explicitly directed.

## Implemented behavior

- The deterministic browser fixture now exercises structured headings, nested lists, definitions, quotations, long code, and grouped-list child progress at exact `390x844` and `820x1180` shells.
- Structured uploads preserve the legacy pre-reflow chapter word count when semantic markers or soft-hyphen joins change rendered text tokenization. Legacy/default extraction remains unchanged.
- Structured mode restores a large top-of-page line only when its sanitized normalized text exactly matches a chapter-owned bookmark descendant on that one-based page. Recovered lines are inserted in source order and are not duplicated when the same line survived legacy filtering.
- Structured mode restores a body-sized, header-filtered top-of-page list line only when it has a classifier-supported explicit list marker and its immediately following source line survived with the existing hanging-indent continuation geometry. Repeated top-zone prose/list-like headers without that continuation evidence remain filtered. Default extraction is unchanged.

## TDD evidence

- Bookmark regression RED: only `Surviving Topic` appeared; the expected page-2 `AI Models: The Landscape for Code Generation` heading was absent.
- Bookmark regression GREEN: `1 passed in 0.49s`.
- Cross-page list regression RED: the recovered item appeared only as the orphan paragraph `and preserve project-wide awareness.` before the surviving list item.
- Mutation RED after correcting the PDF marker fixture: temporarily removing the recovery call reproduced that exact orphan-paragraph failure.
- Final focused GREEN: both top-line regressions passed (`2 passed in 0.58s`).
- Complete parser module: `10 passed in 0.59s`.

## Isolated actual-book evidence

The exact source `backend/storage/books/cfc22d172d94420cb59e8508451c0298.pdf` was submitted through `/books/upload` with a temporary SQLite database and temporary storage under `C:\tmp`. `rag.auto_index_book_background` was replaced with an async no-op; the no-op received the isolated book ID once.

- Sections: 12.
- Stored chapter word count total: 85,787.
- Chapter 1 level-2 heading: `AI Models: The Landscape for Code Generation`.
- Chapter 1 level-3 headings: `Understanding Model Categories` and `Choosing the Right Model for Your Task`.
- Definition label: `Speed optimized`.
- The design-consistent unordered list remained one consecutive four-item response block across source pages `[39, 39, 40, 40]`.
- Its first two items were exactly:
  1. `For rapid prototyping and general coding, models optimized for speed and broad language support work well.`
  2. `For complex debugging and system design, deep reasoning models that can trace through logic methodically are a good choice.`
- Media: 16 rows, ordered per chapter by `after_para_index`, `source_page`, and `page_order`.
- Live `backend/pagemind.db` book 6 before and after: 12 sections, 2,979 paragraphs, 16 media rows, identical record snapshot SHA-256 `327277f033481f590a5fdd990660440171d787b3d94d5c99f0858855d7c9f0cf`.

## Fresh final automated gates

- Backend: `uv run --python 3.12.10 --with pytest --with-requirements backend/requirements.txt pytest backend/tests -q` -> `92 passed, 1 warning in 24.85s`.
- Frontend: `npm.cmd test` -> `21` tests passed, `0` failed.
- Browser: `npm.cmd run test:browser` ->
  - `390x844`: reader `390/390`, code `374/374`, code scroll `356/817`, list marker `disc`, two reloads.
  - `820x1180`: reader `820/820`, code `670/670`, code scroll `518/817`, list marker `disc`, two reloads.
- Build: `npm.cmd run build` -> Vite 6.4.1 transformed `211 modules` and completed with zero errors in `3.52s`.

## Known caveats

- The actual-book upload logged two isolated malformed cover-image candidates (`unsupported colorspace for 'png'`); parsing, 16 valid media rows, and all assertions completed successfully.
- Pytest retains one existing `python_multipart` pending-deprecation warning. The environment also reports existing dangling-package-directory and asyncio fixture-scope notices.
- Chrome emitted Windows Google Update usage-stat permission messages after the passing headless fixture; they did not affect assertions.
- The first sandboxed Vite build attempt could not read its config path; the required rerun outside that restricted sandbox passed. This was an environment access failure, not a build error in the project.
- No CSS metrics failed, so `StructuredTextBlock.module.css` was not changed.
- No manual Chrome UI review or screenshots were performed. Inline formatting, existing-book migration, subheading navigation, OCR, and fixed-layout fidelity remain outside this task.
