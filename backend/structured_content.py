from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any


@dataclass(frozen=True)
class LayoutLine:
    page: int
    y: float
    x: float
    width: float
    text: str
    size: float
    font: str
    flags: int
    paragraph_break_before: bool = False


def normalize_layout_text(text: str) -> str:
    return " ".join(text.casefold().split())


def semantic_hash(text: str, label: str | None = None) -> str:
    visible = f"{label}\n{text}" if label else text
    clean = " ".join(visible.split())[:80]
    return hashlib.md5(clean.encode("utf-8")).hexdigest()[:8]


def classify_page_lines(
    lines: list[LayoutLine],
    *,
    body_size: float,
    heading_levels: dict[str, int],
    scene_break_ys: list[float],
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    prose: list[LayoutLine] = []

    def flush_prose() -> None:
        if not prose:
            return
        blocks.append(
            {
                "type": "paragraph",
                "text": " ".join(item.text.strip() for item in prose),
                "page": prose[0].page,
            }
        )
        prose.clear()

    for index, line in enumerate(lines):
        if line.paragraph_break_before:
            flush_prose()
        normalized = normalize_layout_text(line.text)
        bookmark_level = heading_levels.get(normalized)
        has_surrounding_lines = 0 < index < len(lines) - 1
        previous_gap = line.y - lines[index - 1].y if index else 0
        next_gap = lines[index + 1].y - line.y if index + 1 < len(lines) else 0
        font_heading = (
            has_surrounding_lines
            and line.size >= body_size * 1.35
            and len(line.text.split()) <= 14
            and previous_gap >= body_size * 1.4
            and next_gap >= body_size * 1.4
        )
        if bookmark_level is not None or font_heading:
            flush_prose()
            blocks.append(
                {
                    "type": "heading",
                    "text": line.text.strip(),
                    "level": (
                        max(2, min(3, int(bookmark_level)))
                        if bookmark_level is not None
                        else 3
                    ),
                    "page": line.page,
                }
            )
        else:
            prose.append(line)

    flush_prose()
    return reindex_blocks(blocks)


def reindex_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for index, block in enumerate(blocks):
        if not isinstance(block.get("text"), str):
            raise ValueError("every structured block requires canonical visible text")
        block["index"] = index
        block["para_hash"] = semantic_hash(block["text"], block.get("label"))
    return blocks


def blocks_to_text(blocks: list[dict[str, Any]]) -> str:
    visible = []
    for block in blocks:
        if block.get("label"):
            visible.append(f"{block['label']}\n{block['text']}")
        else:
            visible.append(block["text"])
    return "\n\n".join(part for part in visible if part.strip())
