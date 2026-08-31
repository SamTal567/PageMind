import os
import sys
from pathlib import Path

import fitz


backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from parser import extract_chapters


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
