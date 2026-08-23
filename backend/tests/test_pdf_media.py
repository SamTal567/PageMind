import os
import sys
from pathlib import Path

import fitz
import pytest


backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from pdf_media import extract_page_media, safe_media_path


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


def make_two_page_repeated_image_pdf(path: Path) -> None:
    doc = fitz.open()
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 140), False)
    pix.clear_with(0x4A90E2)
    for _ in range(2):
        page = doc.new_page(width=612, height=792)
        page.insert_image(fitz.Rect(100, 150, 500, 383), pixmap=pix)
    doc.save(path)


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
