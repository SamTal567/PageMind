import os
import sys
from pathlib import Path

import fitz
import pytest


backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import parser
from parser import extract_chapters, extract_paragraphs
from pdf_media import MediaBudget, extract_page_media, safe_media_path


def make_detailed_figure_pixmap() -> fitz.Pixmap:
    figure = fitz.open()
    canvas = figure.new_page(width=240, height=140)
    canvas.draw_rect(
        fitz.Rect(0, 0, 240, 140),
        color=(0, 0, 0),
        fill=(0, 0, 0),
    )
    canvas.draw_rect(
        fitz.Rect(18, 18, 92, 82),
        color=(1, 0.85, 0),
        fill=(1, 0.85, 0),
    )
    canvas.draw_circle(
        fitz.Point(164, 50),
        34,
        color=(0.9, 0.05, 0.05),
        fill=(0.9, 0.05, 0.05),
    )
    canvas.insert_text(
        fitz.Point(18, 124),
        "FIGURE 123",
        fontsize=18,
        color=(1, 1, 1),
    )
    pix = canvas.get_pixmap(alpha=False)
    figure.close()
    return pix


def make_media_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 72), "Chapter 1", fontsize=20)
    page.insert_text((72, 110), "Opening paragraph with enough text for parsing.", fontsize=12)

    pix = make_detailed_figure_pixmap()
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


def make_two_page_repeated_image_pdf(path: Path) -> None:
    doc = fitz.open()
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 92, 50), False)
    pix.clear_with(0x4A90E2)
    for page_number in range(1, 3):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 72), f"Chapter {page_number}", fontsize=20)
        page.insert_text(
            (72, 110),
            f"Body text for chapter {page_number} keeps the parser in its normal chapter flow.",
            fontsize=12,
        )
        page.insert_image(fitz.Rect(260, 150, 352, 200), pixmap=pix)
    doc.save(path)


def make_two_page_repeated_large_image_pdf(path: Path) -> None:
    doc = fitz.open()
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)
    for page_number in range(1, 3):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 72), f"Chapter {page_number}", fontsize=20)
        page.insert_text(
            (72, 110),
            f"Body text for chapter {page_number} accompanies a substantial repeated figure.",
            fontsize=12,
        )
        page.insert_image(fitz.Rect(100, 150, 500, 383), pixmap=pix)
    doc.save(path)


def make_shared_page_chapters_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 72), "Chapter 1", fontsize=20)
    page.insert_text((72, 110), "The first chapter has its own opening paragraph.", fontsize=12)
    page.insert_text((72, 300), "Chapter 2", fontsize=20)
    page.insert_text((72, 335), "The second chapter starts before the figure.", fontsize=12)

    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)
    page.insert_image(fitz.Rect(100, 370, 500, 603), pixmap=pix)
    doc.save(path)


def make_text_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 72), "Chapter 1", fontsize=20)
    page.insert_text((72, 110), "A text-only paragraph remains exactly the same.", fontsize=12)
    doc.save(path)


def make_two_page_anchor_pdf(path: Path) -> None:
    doc = fitz.open()
    first = doc.new_page(width=612, height=792)
    first_pix = make_detailed_figure_pixmap()
    first.insert_image(fitz.Rect(100, 120, 500, 353), pixmap=first_pix)

    second = doc.new_page(width=612, height=792)
    second.insert_text((72, 100), "First page-owned paragraph.", fontsize=12)
    second.insert_text((90, 180), "Second page-owned paragraph.", fontsize=12)
    second_pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    second_pix.clear_with(0x4A90E2)
    second.insert_image(fitz.Rect(100, 260, 500, 493), pixmap=second_pix)

    doc.set_toc([[1, "Only Chapter", 1]])
    doc.save(path)
    doc.close()


def make_table_with_embedded_image_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    x0, y0, cell_w, cell_h = 100, 150, 130, 68

    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)
    page.insert_image(fitz.Rect(120, 180, 470, 340), pixmap=pix)
    for row in range(4):
        page.draw_line((x0, y0 + row * cell_h), (x0 + 3 * cell_w, y0 + row * cell_h))
    for col in range(4):
        page.draw_line((x0 + col * cell_w, y0), (x0 + col * cell_w, y0 + 3 * cell_h))
    page.insert_text((x0 + 8, y0 + 22), "Metric", fontsize=10)
    page.insert_text((x0 + cell_w + 8, y0 + 22), "A", fontsize=10)
    page.insert_text((x0 + 2 * cell_w + 8, y0 + 22), "B", fontsize=10)
    doc.save(path)


def test_extracts_meaningful_image_as_png(tmp_path):
    pdf_path = tmp_path / "image.pdf"
    make_media_pdf(pdf_path)

    with fitz.open(pdf_path) as doc:
        items = extract_page_media(doc[0], 1, tmp_path / "out")

    image = next(item for item in items if item["media_type"] == "image")
    image_path = Path(image["temporary_file_path"])
    assert image_path.read_bytes().startswith(b"\x89PNG")
    extracted = fitz.Pixmap(image_path)
    channels = extracted.n
    colors = {
        tuple(extracted.samples[offset : offset + 3])
        for offset in range(0, len(extracted.samples), channels)
    }
    luminances = [sum(color) / 3 for color in colors]
    assert len(colors) >= 4
    assert min(luminances) < 50 < 200 < max(luminances)
    assert image["width"] > 0 and image["height"] > 0
    assert image["source_page"] == 1
    assert image["page_order"] == 0
    assert image_path.is_relative_to(tmp_path.resolve())
    assert len(image["bbox"]) == 4


def test_detects_table_and_renders_two_x_crop(tmp_path):
    pdf_path = tmp_path / "table.pdf"
    make_media_pdf(pdf_path)

    with fitz.open(pdf_path) as doc:
        items = extract_page_media(doc[0], 1, tmp_path / "out")

    table = next(item for item in items if item["media_type"] == "table")
    x0, y0, x1, y1 = table["bbox"]
    assert table["width"] == pytest.approx((x1 - x0) * 2, abs=2)
    assert table["height"] == pytest.approx((y1 - y0) * 2, abs=2)
    assert Path(table["temporary_file_path"]).is_relative_to(tmp_path.resolve())


def test_identical_images_have_same_content_hash(tmp_path):
    pdf_path = tmp_path / "repeated.pdf"
    make_two_page_repeated_image_pdf(pdf_path)

    with fitz.open(pdf_path) as doc:
        first = next(
            item
            for item in extract_page_media(doc[0], 1, tmp_path / "one")
            if item["media_type"] == "image"
        )
        second = next(
            item
            for item in extract_page_media(doc[1], 2, tmp_path / "two")
            if item["media_type"] == "image"
        )

    assert first["content_hash"] == second["content_hash"]
    assert len(first["content_hash"]) == 64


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


def test_table_detection_failure_keeps_valid_image(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)

    class PageWithBrokenTables:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            raise RuntimeError("broken table detector")

        def get_text(self, *_args, **_kwargs):
            return {"blocks": [{
                "type": 1,
                "bbox": (100, 150, 500, 383),
                "image": pix.tobytes("png"),
                "width": 240,
                "height": 140,
            }]}

    items = extract_page_media(PageWithBrokenTables(), 1, tmp_path / "out")
    assert [item["media_type"] for item in items] == ["image"]


def test_malformed_image_candidate_does_not_discard_valid_image(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)

    class PageWithMalformedImage:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            return []

        def get_text(self, *_args, **_kwargs):
            return {"blocks": [
                {"type": 1, "bbox": (90, 100, 330, 240), "image": b"not-an-image"},
                {
                    "type": 1,
                    "bbox": (100, 300, 500, 533),
                    "image": pix.tobytes("png"),
                    "width": 240,
                    "height": 140,
                },
            ]}

    items = extract_page_media(PageWithMalformedImage(), 1, tmp_path / "out")
    assert len(items) == 1
    assert items[0]["bbox"] == (100.0, 300.0, 500.0, 533.0)


def test_edge_band_decorative_image_is_filtered(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 200, 40), False)
    pix.clear_with(0x4A90E2)

    class PageWithHeaderDecoration:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            return []

        def get_text(self, *_args, **_kwargs):
            return {"blocks": [{
                "type": 1,
                "bbox": (100, 10, 300, 50),
                "image": pix.tobytes("png"),
                "width": 200,
                "height": 40,
            }]}

    assert extract_page_media(PageWithHeaderDecoration(), 1, tmp_path / "out") == []


def test_decoded_pixel_and_document_budgets_skip_only_excess_candidates(tmp_path):
    large = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    large.clear_with(0x4A90E2)
    small = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 60), False)
    small.clear_with(0xD4A017)

    class BudgetPage:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            return []

        def get_text(self, *_args, **_kwargs):
            return {"blocks": [
                {
                    "type": 1,
                    "bbox": (80, 100, 320, 240),
                    "image": large.tobytes("png"),
                    "width": 240,
                    "height": 140,
                },
                {
                    "type": 1,
                    "bbox": (80, 300, 280, 420),
                    "image": small.tobytes("png"),
                    "width": 100,
                    "height": 60,
                },
            ]}

    budget = MediaBudget(max_item_pixels=10_000, max_document_items=1)
    first = extract_page_media(BudgetPage(), 1, tmp_path / "one", budget=budget)
    second = extract_page_media(BudgetPage(), 2, tmp_path / "two", budget=budget)
    assert [(item["width"], item["height"]) for item in first] == [(100, 60)]
    assert second == []

    page_count_budget = MediaBudget(max_item_pixels=50_000, max_page_items=1)
    page_limited = extract_page_media(
        BudgetPage(), 3, tmp_path / "page-count", budget=page_count_budget
    )
    assert len(page_limited) == 1

    page_byte_budget = MediaBudget(max_item_pixels=50_000, max_page_bytes=1)
    assert extract_page_media(
        BudgetPage(), 4, tmp_path / "page-bytes", budget=page_byte_budget
    ) == []

    document_byte_budget = MediaBudget(max_item_pixels=50_000, max_document_bytes=1)
    assert extract_page_media(
        BudgetPage(), 5, tmp_path / "document-bytes", budget=document_byte_budget
    ) == []


def test_invalid_table_bbox_does_not_hide_an_image(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)

    class InvalidTable:
        bbox = ("invalid",)

    class PageWithInvalidTable:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            return [InvalidTable()]

        def get_text(self, *_args, **_kwargs):
            return {
                "blocks": [
                    {
                        "type": 1,
                        "bbox": (100, 150, 500, 383),
                        "image": pix.tobytes("png"),
                    }
                ]
            }

    items = extract_page_media(PageWithInvalidTable(), 1, tmp_path / "out")
    assert [item["media_type"] for item in items] == ["image"]


def test_failed_table_crop_does_not_discard_other_table(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)

    class Table:
        def __init__(self, bbox):
            self.bbox = bbox

    class PageWithOneBrokenCrop:
        rect = fitz.Rect(0, 0, 612, 792)

        def find_tables(self):
            return [Table((80, 100, 320, 240)), Table((80, 300, 320, 440))]

        def get_pixmap(self, *, clip, **_kwargs):
            if clip.y0 < 200:
                raise RuntimeError("malformed crop")
            return pix

        def get_text(self, *_args, **_kwargs):
            return {"blocks": []}

    items = extract_page_media(PageWithOneBrokenCrop(), 1, tmp_path / "out")
    assert len(items) == 1
    assert items[0]["media_type"] == "table"
    assert items[0]["bbox"] == (80.0, 300.0, 320.0, 440.0)


def test_write_failure_removes_partial_media(tmp_path, monkeypatch):
    pdf_path = tmp_path / "image.pdf"
    make_media_pdf(pdf_path)
    output_dir = tmp_path / "out"
    original_write_bytes = Path.write_bytes

    def write_then_fail(path, data):
        original_write_bytes(path, data)
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", write_then_fail)
    with fitz.open(pdf_path) as doc:
        assert extract_page_media(doc[0], 1, output_dir) == []

    assert list(output_dir.iterdir()) == []


def test_cleanup_unlink_failure_is_best_effort(tmp_path, monkeypatch):
    pdf_path = tmp_path / "image.pdf"
    make_media_pdf(pdf_path)
    original_write_bytes = Path.write_bytes

    def write_then_fail(path, data):
        original_write_bytes(path, data)
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", write_then_fail)
    monkeypatch.setattr(Path, "unlink", lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("locked")))
    with fitz.open(pdf_path) as doc:
        assert extract_page_media(doc[0], 1, tmp_path / "out") == []


def test_repeated_image_cleanup_failure_preserves_text_result(tmp_path, monkeypatch):
    pdf_path = tmp_path / "repeated.pdf"
    make_two_page_repeated_image_pdf(pdf_path)
    monkeypatch.setattr(
        Path,
        "unlink",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("locked")),
    )

    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")

    assert len(chapters) == 2
    assert all(chapter["text_content"] for chapter in chapters)
    assert sum(len(chapter.get("media", [])) for chapter in chapters) == 0


def test_extract_chapters_keeps_text_and_adds_media_anchors(tmp_path):
    pdf_path = tmp_path / "mixed.pdf"
    make_media_pdf(pdf_path)
    baseline = extract_chapters(str(pdf_path))
    enriched = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert [c["text_content"] for c in enriched] == [c["text_content"] for c in baseline]
    assert [extract_paragraphs(c["text_content"]) for c in enriched] == [
        extract_paragraphs(c["text_content"]) for c in baseline
    ]
    assert all("media" not in chapter for chapter in baseline)
    assert enriched[0]["media"]
    assert all(item["after_para_index"] >= -1 for item in enriched[0]["media"])
    assert all(not key.startswith("_") for chapter in enriched for key in chapter)


def test_media_after_heading_on_shared_page_uses_new_chapter(tmp_path):
    pdf_path = tmp_path / "shared-page.pdf"
    make_shared_page_chapters_pdf(pdf_path)
    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert len(chapters) == 2
    assert chapters[0].get("media", []) == []
    assert [item["media_type"] for item in chapters[1]["media"]] == ["image"]

    structured = extract_chapters(
        str(pdf_path), media_output_dir=tmp_path / "structured-media", structured_text=True
    )
    assert [chapter["text_content"] for chapter in structured] == [
        "The first chapter has its own opening paragraph.",
        "The second chapter starts before the figure.",
    ]
    assert [block["text"] for block in structured[0]["blocks"]] == [
        "The first chapter has its own opening paragraph."
    ]
    assert [block["text"] for block in structured[1]["blocks"]] == [
        "The second chapter starts before the figure."
    ]
    assert all("Chapter 1" not in block["text"] for block in structured[0]["blocks"])
    assert all("Chapter 2" not in block["text"] for block in structured[1]["blocks"])
    assert structured[0].get("media", []) == []
    assert structured[1]["media"][0]["after_para_index"] == 0


def test_media_anchors_use_exact_default_and_structured_page_indices(tmp_path):
    pdf_path = tmp_path / "two-page-anchors.pdf"
    make_two_page_anchor_pdf(pdf_path)

    legacy = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "legacy-media")
    structured = extract_chapters(
        str(pdf_path), media_output_dir=tmp_path / "structured-media", structured_text=True
    )

    assert [item["after_para_index"] for item in legacy[0]["media"]] == [-1, 1]
    assert [item["after_para_index"] for item in structured[0]["media"]] == [-1, 1]
    assert [block["index"] for block in structured[0]["blocks"]] == [0, 1]
    assert [block["page"] for block in structured[0]["blocks"]] == [2, 2]


def test_media_failure_preserves_text_chapters(tmp_path, monkeypatch):
    pdf_path = tmp_path / "text.pdf"
    make_text_pdf(pdf_path)
    baseline = extract_chapters(str(pdf_path))

    def raise_media_error(*args, **kwargs):
        raise RuntimeError("media extraction failed")

    monkeypatch.setattr(parser, "extract_page_media", raise_media_error)
    enriched = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert [chapter["text_content"] for chapter in enriched] == [chapter["text_content"] for chapter in baseline]


def test_repeated_small_image_is_removed_across_pages(tmp_path):
    pdf_path = tmp_path / "repeated.pdf"
    make_two_page_repeated_image_pdf(pdf_path)
    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert sum(len(chapter.get("media", [])) for chapter in chapters) == 0


def test_repeated_substantial_image_is_preserved_across_pages(tmp_path):
    pdf_path = tmp_path / "repeated-large.pdf"
    make_two_page_repeated_large_image_pdf(pdf_path)
    chapters = extract_chapters(str(pdf_path), media_output_dir=tmp_path / "media")
    assert sum(len(chapter.get("media", [])) for chapter in chapters) == 2


def test_vector_diagram_is_preserved_without_raster_or_table(tmp_path):
    with fitz.open() as doc:
        page = doc.new_page()
        page.draw_circle((180, 275), 60, color=(0, 0.2, 0.5))
        page.draw_line((120, 275), (240, 275))
        page.draw_line((180, 215), (180, 335))
        items = extract_page_media(page, 1, tmp_path)
        assert [i["media_type"] for i in items] == ["image"]
        assert Path(items[0]["temporary_file_path"]).is_file()


def test_full_page_art_is_preserved_only_without_body_text(tmp_path):
    with fitz.open() as doc:
        page = doc.new_page(width=300, height=450)
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 300, 450), False)
        pix.clear_with(175)
        page.insert_image(page.rect, pixmap=pix)
        assert len(extract_page_media(page, 1, tmp_path)) == 1
        page.insert_text((45, 90), "Text on a decorative background.")
        assert not extract_page_media(page, 2, tmp_path)
