import os
import sys
from pathlib import Path

import fitz


backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import structured_content
import parser as parser_module
from parser import compute_para_hash, extract_chapters, extract_paragraphs
from structured_content import blocks_to_text


def make_hierarchical_toc_pdf(path: Path) -> None:
    document = fitz.open()
    pages = [
        "Cover text",
        "Preface text",
        "Part I\nFoundations",
        "Chapter 1\nFirst Chapter\n\nChapter one body text.",
        "A chapter overview with body text.",
        "Chapter notes with body text.",
        "Chapter exercises with body text.",
        "Chapter 2\nSecond Chapter\n\nChapter two body text.",
        "A chapter-two section with body text.",
    ]
    for text in pages:
        page = document.new_page(width=612, height=792)
        page.insert_textbox(fitz.Rect(72, 72, 540, 720), text, fontsize=12)

    document.set_toc([
        [1, "Cover", 1],
        [1, "Preface", 2],
        [1, "Part I. Foundations", 3],
        [2, "Chapter 1. First Chapter", 4],
        [3, "Chapter 1.1 Overview", 5],
        [3, "Chapter 1.2 Notes", 6],
        [3, "Chapter 1.3 Exercises", 7],
        [2, "Chapter 2. Second Chapter", 8],
        [3, "Chapter Two Section", 9],
    ])
    document.save(path)
    document.close()


def make_structured_toc_pdf(path: Path) -> None:
    document = fitz.open()

    first = document.new_page(width=612, height=792)
    first.insert_text((72, 30), "RUNNING HEADER", fontsize=9)
    first.insert_text((72, 80), "Chapter 1. Foundations", fontsize=18.9)
    first.insert_text((72, 125), "Architecture", fontsize=15.8)
    first.insert_text((72, 165), "T", fontsize=18.9)
    first.insert_text((90, 185), "he office\u00a0file starts here.", fontsize=10.5)

    second = document.new_page(width=612, height=792)
    second.insert_text((72, 30), "RUNNING HEADER", fontsize=9)
    second.insert_text((72, 90), "Patterns", fontsize=15.8)
    second.insert_text((72, 135), "- First structured item", fontsize=10.5)
    second.insert_text((82.5, 149), "continues here.", fontsize=10.5)

    third = document.new_page(width=612, height=792)
    third.insert_text((72, 30), "RUNNING HEADER", fontsize=9)
    third.insert_text((72, 80), "Chapter 2. Next", fontsize=18.9)
    third.insert_text((72, 125), "Later Topic", fontsize=15.8)
    third.insert_text((90, 165), "Second chapter body.", fontsize=10.5)

    document.set_toc(
        [
            [1, "Book", 1],
            [2, "Chapter 1. Foundations", 1],
            [3, "Architecture", 1],
            [4, "Patterns", 2],
            [2, "Chapter 2. Next", 3],
            [3, "Later Topic", 3],
        ]
    )
    document.save(path)
    document.close()


def test_hierarchical_toc_uses_real_chapters_and_preserves_front_matter(tmp_path):
    pdf_path = tmp_path / "hierarchical-toc.pdf"
    make_hierarchical_toc_pdf(pdf_path)

    chapters = extract_chapters(str(pdf_path))

    assert [chapter["title"] for chapter in chapters] == [
        "Front Matter",
        "Chapter 1. First Chapter",
        "Chapter 2. Second Chapter",
    ]
    assert "Cover text" in chapters[0]["text_content"]
    assert "Preface text" in chapters[0]["text_content"]
    assert "Part I" in chapters[0]["text_content"]
    assert "chapter overview" in chapters[1]["text_content"]
    assert "Chapter notes" in chapters[1]["text_content"]
    assert "Chapter exercises" in chapters[1]["text_content"]
    assert "chapter-two section" in chapters[2]["text_content"]


def test_flat_toc_keeps_plain_chapter_titles(tmp_path):
    pdf_path = tmp_path / "flat-toc.pdf"
    document = fitz.open()
    for text in ["Alice\n\nFirst chapter text.", "Bob\n\nSecond chapter text."]:
        page = document.new_page(width=612, height=792)
        page.insert_textbox(fitz.Rect(72, 72, 540, 720), text, fontsize=12)
    document.set_toc([[1, "Alice", 1], [1, "Bob", 2]])
    document.save(pdf_path)
    document.close()

    chapters = extract_chapters(str(pdf_path))

    assert [chapter["title"] for chapter in chapters] == ["Alice", "Bob"]


def test_structured_fixture_freezes_exact_default_output(tmp_path):
    pdf_path = tmp_path / "structured-toc.pdf"
    make_structured_toc_pdf(pdf_path)

    chapters = extract_chapters(str(pdf_path))

    assert chapters == [
        {
            "number": 1,
            "title": "Chapter 1. Foundations",
            "start_page": 1,
            "text_content": (
                "Architecture\n\nThe office file starts here.\n\nPatterns\n\n"
                "- First structured item\ncontinues here."
            ),
        },
        {
            "number": 2,
            "title": "Chapter 2. Next",
            "start_page": 3,
            "text_content": "Later Topic\n\nSecond chapter body.",
        },
    ]
    assert all("blocks" not in chapter for chapter in chapters)
    assert [
        paragraph["para_hash"]
        for paragraph in extract_paragraphs(chapters[0]["text_content"])
    ] == [
        compute_para_hash("Architecture"),
        compute_para_hash("The office file starts here."),
        compute_para_hash("Patterns"),
        compute_para_hash("- First structured item continues here."),
    ]


def test_structured_toc_owns_descendants_and_normalized_visible_text(tmp_path):
    pdf_path = tmp_path / "structured-toc.pdf"
    make_structured_toc_pdf(pdf_path)

    chapters = extract_chapters(str(pdf_path), structured_text=True)
    first = chapters[0]

    assert [block["type"] for block in first["blocks"]] == [
        "heading",
        "paragraph",
        "heading",
        "list_item",
    ]
    assert [
        block["level"] for block in first["blocks"] if block["type"] == "heading"
    ] == [2, 3]
    assert [block["page"] for block in first["blocks"]] == [1, 1, 2, 2]
    assert first["text_content"] == (
        "Architecture\n\nThe office file starts here.\n\n"
        "Patterns\n\nFirst structured item continues here."
    )
    assert first["text_content"] == blocks_to_text(first["blocks"])
    assert [block["para_hash"] for block in first["blocks"]] == [
        compute_para_hash("Architecture"),
        compute_para_hash("The office file starts here."),
        compute_para_hash("Patterns"),
        compute_para_hash("First structured item continues here."),
    ]
    assert "Chapter 1. Foundations" not in first["text_content"]
    assert [block.get("level") for block in chapters[1]["blocks"]] == [2, None]


def test_structured_classification_falls_back_only_for_failed_fragment(
    tmp_path, monkeypatch, caplog
):
    pdf_path = tmp_path / "structured-toc.pdf"
    make_structured_toc_pdf(pdf_path)
    original = structured_content.classify_page_lines

    def fail_second_page(lines, **kwargs):
        if lines and lines[0].page == 2:
            raise RuntimeError("fixture text must not be logged")
        return original(lines, **kwargs)

    monkeypatch.setattr(structured_content, "classify_page_lines", fail_second_page)
    with caplog.at_level("ERROR"):
        first = extract_chapters(str(pdf_path), structured_text=True)[0]

    assert [block["type"] for block in first["blocks"]] == [
        "heading",
        "paragraph",
        "paragraph",
        "paragraph",
    ]
    assert [block["page"] for block in first["blocks"]] == [1, 1, 2, 2]
    assert first["text_content"] == (
        "Architecture\n\nThe office file starts here.\n\n"
        "Patterns\n\n- First structured item continues here."
    )
    assert all(
        block["para_hash"] == compute_para_hash(block["text"])
        for block in first["blocks"]
    )
    assert "page 2" in caplog.text
    assert "structured_classification" in caplog.text
    assert all(
        "fixture text must not be logged" not in record.getMessage()
        for record in caplog.records
    )


def test_structured_tier_two_keeps_lines_after_sanitized_away_repaired_line(
    tmp_path, monkeypatch
):
    pdf_path = tmp_path / "tier-two-sanitized-line.pdf"
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    for y, text, size in [
        (72, "Chapter 1", 20),
        (110, "First visible body line.", 12),
        (220, "Chapter 2", 20),
        (258, "Second visible body line.", 12),
        (368, "Chapter 3", 20),
        (406, "Third visible body line.", 12),
    ]:
        page.insert_text((72, y), text, fontsize=size)
    document.save(pdf_path)
    document.close()

    extract_layout_lines = parser_module._extract_layout_lines

    def inject_sanitized_away_line(page, page_number):
        lines = extract_layout_lines(page, page_number)
        lines.append(
            parser_module.LayoutLine(
                page=page_number,
                y=90,
                x=72,
                width=0,
                text="\u200b",
                size=12,
                font="Helvetica",
                flags=0,
                source_ordinal=len(lines),
            )
        )
        return sorted(lines, key=lambda line: (line.y, line.x, line.source_ordinal))

    monkeypatch.setattr(
        parser_module, "_extract_layout_lines", inject_sanitized_away_line
    )

    legacy = extract_chapters(str(pdf_path))
    structured = extract_chapters(str(pdf_path), structured_text=True)
    expected_text = [
        "First visible body line.",
        "Second visible body line.",
        "Third visible body line.",
    ]

    assert [chapter["text_content"] for chapter in legacy] == expected_text
    assert [chapter["text_content"] for chapter in structured] == expected_text
    structured_block_text = [
        [block["text"] for block in chapter["blocks"]] for chapter in structured
    ]
    assert structured_block_text == [[text] for text in expected_text]
