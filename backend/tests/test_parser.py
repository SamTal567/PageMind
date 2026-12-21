import asyncio
import os
import sys
from pathlib import Path

import aiosqlite
import fitz


backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import structured_content
import db as database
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


def make_header_filtered_bookmark_pdf(path: Path) -> None:
    document = fitz.open()

    first = document.new_page(width=612, height=792)
    first.insert_text((72, 80), "Chapter 1. Root", fontsize=18.9)
    first.insert_text(
        (72, 125),
        "Opening body text supplies enough representative prose for sizing.",
        fontsize=10.5,
    )

    second = document.new_page(width=612, height=792)
    second.insert_text(
        (72, 30), "AI Models: The Landscape for Code Generation", fontsize=18.9
    )
    second.insert_text(
        (72, 90),
        "First page-two body line supplies representative prose for sizing.",
        fontsize=10.5,
    )

    third = document.new_page(width=612, height=792)
    third.insert_text(
        (72, 30), "AI Models: The Landscape for Code Generation", fontsize=18.9
    )
    third.insert_text(
        (72, 90),
        "Wrong-page body line supplies representative prose for sizing.",
        fontsize=10.5,
    )

    fourth = document.new_page(width=612, height=792)
    fourth.insert_text((72, 30), "Surviving Topic", fontsize=18.9)
    fourth.insert_text((72, 90), "Surviving Topic", fontsize=18.9)
    fourth.insert_text(
        (72, 130),
        "Duplicate-page body line supplies representative prose for sizing.",
        fontsize=10.5,
    )

    fifth = document.new_page(width=612, height=792)
    fifth.insert_text((72, 80), "Chapter 2. Next", fontsize=18.9)
    fifth.insert_text(
        (72, 125),
        "Second chapter body supplies enough representative prose for sizing.",
        fontsize=10.5,
    )

    document.set_toc(
        [
            [1, "Book", 1],
            [2, "Chapter 1. Root", 1],
            [3, "AI Models: The Landscape for Code Generation", 2],
            [3, "Surviving Topic", 4],
            [2, "Chapter 2. Next", 5],
        ]
    )
    document.save(path)
    document.close()


def make_header_filtered_list_continuation_pdf(path: Path) -> None:
    document = fitz.open()

    first = document.new_page(width=612, height=792)
    first.insert_text((72, 30), "* RELEASE NOTES", fontsize=10.5)
    first.insert_text((72, 80), "Chapter 1. Root", fontsize=18.9)
    first.insert_text((72, 125), "Opening body text for the first chapter.", fontsize=10.5)

    second = document.new_page(width=612, height=792)
    second.insert_text((72, 30), "* RELEASE NOTES", fontsize=10.5)
    second.insert_text(
        (80.5, 60),
        "* For working with a large codebase, choose a wide context window",
        fontsize=10.5,
    )
    second.insert_text(
        (90, 75), "and preserve project-wide awareness.", fontsize=10.5
    )
    second.insert_text(
        (80.5, 110),
        "* For budget-conscious teams, use open source models.",
        fontsize=10.5,
    )

    third = document.new_page(width=612, height=792)
    third.insert_text((72, 30), "* RELEASE NOTES", fontsize=10.5)
    third.insert_text((72, 90), "Later body text in the first chapter.", fontsize=10.5)

    fourth = document.new_page(width=612, height=792)
    fourth.insert_text((72, 80), "Chapter 2. Next", fontsize=18.9)
    fourth.insert_text((72, 125), "Second chapter body text.", fontsize=10.5)

    document.set_toc(
        [
            [1, "Book", 1],
            [2, "Chapter 1. Root", 1],
            [2, "Chapter 2. Next", 4],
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


def test_structured_recovers_only_page_owned_top_bookmark_heading(tmp_path):
    pdf_path = tmp_path / "header-filtered-bookmark.pdf"
    make_header_filtered_bookmark_pdf(pdf_path)

    expected_legacy = extract_chapters(str(pdf_path))
    structured = extract_chapters(str(pdf_path), structured_text=True)

    headings = [
        (block["text"], block["level"], block["page"])
        for block in structured[0]["blocks"]
        if block["type"] == "heading"
    ]
    assert headings == [
        ("AI Models: The Landscape for Code Generation", 2, 2),
        ("Surviving Topic", 2, 4),
    ]
    assert [block["page"] for block in structured[0]["blocks"]] == [1, 2, 2, 3, 4, 4]
    assert extract_chapters(str(pdf_path)) == expected_legacy


def test_structured_recovers_only_top_list_marker_with_hanging_continuation(tmp_path):
    pdf_path = tmp_path / "header-filtered-list-continuation.pdf"
    make_header_filtered_list_continuation_pdf(pdf_path)

    expected_legacy = extract_chapters(str(pdf_path))
    structured = extract_chapters(str(pdf_path), structured_text=True)

    page_two_blocks = [
        block for block in structured[0]["blocks"] if block["page"] == 2
    ]
    assert [(block["type"], block["text"]) for block in page_two_blocks] == [
        (
            "list_item",
            "For working with a large codebase, choose a wide context window "
            "and preserve project-wide awareness.",
        ),
        (
            "list_item",
            "For budget-conscious teams, use open source models.",
        ),
    ]
    assert all(
        "RELEASE NOTES" not in block["text"]
        for block in structured[0]["blocks"]
    )
    assert extract_chapters(str(pdf_path)) == expected_legacy


def test_structured_chapters_retain_legacy_word_count_metadata(tmp_path):
    pdf_path = tmp_path / "structured-toc.pdf"
    make_structured_toc_pdf(pdf_path)

    legacy = extract_chapters(str(pdf_path))
    structured = extract_chapters(str(pdf_path), structured_text=True)

    assert "word_count" not in legacy[0]
    assert structured[0]["word_count"] == len(legacy[0]["text_content"].split())
    assert structured[0]["word_count"] == len(structured[0]["text_content"].split()) + 1


def test_insert_chapters_prefers_supplied_word_count_with_text_fallback(tmp_path):
    async def scenario():
        async with aiosqlite.connect(tmp_path / "word-count.db") as connection:
            await connection.execute(
                """CREATE TABLE chapters (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       book_id INTEGER NOT NULL,
                       number INTEGER NOT NULL,
                       title TEXT,
                       start_page INTEGER NOT NULL,
                       text_content TEXT NOT NULL,
                       word_count INTEGER NOT NULL
                   )"""
            )
            await database.insert_chapters(
                connection,
                1,
                [
                    {
                        "number": 1,
                        "title": "Structured",
                        "start_page": 1,
                        "text_content": "marker omitted",
                        "word_count": 3,
                    },
                    {
                        "number": 2,
                        "title": "Legacy",
                        "start_page": 2,
                        "text_content": "computed fallback remains",
                    },
                ],
            )
            rows = await (
                await connection.execute(
                    "SELECT number, word_count FROM chapters ORDER BY number"
                )
            ).fetchall()
            return rows

    assert asyncio.run(scenario()) == [(1, 3), (2, 3)]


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


def test_repeated_dialogue_survives_in_body():
    lines = [(y, 10, "I disagree.", 12, 80) for y in (95, 330, 520)]
    assert parser_module._strip_headers_footers(lines, 1000, {"i disagree.": 4}) == lines[1:]


def test_unsegmented_long_pdf_preserves_layout_and_pages(tmp_path):
    path = tmp_path / "long.pdf"
    with fitz.open() as doc:
        for number in range(18):
            page = doc.new_page()
            page.insert_text((65, 128), "An ordinary opening sentence for this section.", fontsize=11)
            page.insert_text((65, 164), "Useful expressions", fontsize=13, fontname="hebo")
            for i in range(35):
                page.insert_text((65, 194+i*15), f"Example {number}-{i} lets the reader practise speaking a little every day.", fontsize=11)
        doc.save(path)
    chapters = extract_chapters(str(path), structured_text=True)
    assert len(chapters) == 2
    assert [b["page"] for c in chapters for b in c["blocks"] if b["type"] == "heading"] == list(range(1,19))


def test_named_chapter_descendant_is_an_in_chapter_heading(tmp_path):
    path = tmp_path / "named.pdf"
    with fitz.open() as doc:
        for title in ["Early years", "The journey", "Returning home"]:
            page = doc.new_page()
            page.insert_text((65, 94), title, fontsize=12)
            page.insert_text((65, 128), "Ordinary prose with enough words to establish a body font.", fontsize=12)
        doc.set_toc([[1, "Early years", 1], [2, "The journey", 2], [1, "Returning home", 3]])
        doc.save(path)
    chapters = extract_chapters(str(path), structured_text=True)
    assert [c["title"] for c in chapters] == ["Early years", "Returning home"]
    assert chapters[0]["blocks"][1]["type"] == "heading"
    assert chapters[0]["blocks"][1]["text"] == "The journey"
