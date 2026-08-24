"""Filesystem lifecycle helpers for media extracted from source PDFs."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path


logger = logging.getLogger(__name__)


def book_media_dir(media_root: Path, book_id: int) -> Path:
    root = media_root.resolve()
    target = (root / str(int(book_id))).resolve()
    if target.parent != root:
        raise ValueError("Invalid book media directory")
    return target


def finalize_book_media(
    media_root: Path,
    book_id: int,
    chapter_rows: list,
    chapters: list,
    temp_root: Path,
) -> list[tuple[int, list[dict]]]:
    """Move staged chapter media into a validated per-book directory."""
    if len(chapter_rows) != len(chapters):
        raise ValueError("chapter_rows and chapters must have equal lengths")

    temp = temp_root.resolve()
    target = book_media_dir(media_root, book_id)
    planned_moves = []
    finalized = []

    for chapter_row, chapter in zip(chapter_rows, chapters):
        chapter_media = []
        for item in chapter.get("media", []):
            source = Path(item["temporary_file_path"]).resolve()
            if not source.is_relative_to(temp) or not source.is_file():
                raise ValueError("Invalid temporary media path")

            filename = (
                f"{item['media_type']}-p{item['source_page']}-{item['page_order']}-"
                f"{item['content_hash'][:8]}.png"
            )
            destination = (target / filename).resolve()
            if destination.parent != target:
                raise ValueError("Invalid final media path")

            final_item = {key: value for key, value in item.items() if key != "temporary_file_path"}
            final_item["file_path"] = str(destination)
            chapter_media.append(final_item)
            planned_moves.append((source, destination))
        finalized.append((chapter_row["id"], chapter_media))

    if planned_moves:
        target.mkdir(parents=True, exist_ok=True)
        for source, destination in planned_moves:
            shutil.move(str(source), str(destination))
    return finalized


def remove_book_media(media_root: Path, book_id: int) -> None:
    """Best-effort cleanup of one validated numeric book directory."""
    target = book_media_dir(media_root, book_id)
    if not target.exists():
        return
    try:
        shutil.rmtree(target)
    except OSError:
        logger.exception("Failed to remove PDF media directory %s", target)
