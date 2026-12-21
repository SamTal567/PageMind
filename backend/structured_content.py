from __future__ import annotations

from dataclasses import dataclass
import hashlib
import logging
import re
from typing import Any


_UNORDERED_MARKER_RE = re.compile(r"^\s*([•◦▪‣●○■□◆❖➢►✓✔·\uf0b7]|[*–-](?=\s))\s*(\S.*)$")
_ORDERED_MARKER_RE = re.compile(
    r"^\s*(\((?:\d{1,3}|[a-z]|[ivxlcdm]+)\)|(?:\d{1,3}|[a-z]|[ivxlcdm]+)[.)])\s+(.+)$", re.I
)

logger = logging.getLogger(__name__)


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
    source_ordinal: int = -1
    content_x: float | None = None


@dataclass(frozen=True)
class PageFragment:
    page: int
    lines: tuple[LayoutLine, ...]
    legacy_text: str
    heading_levels: dict[str, int]
    scene_break_ys: tuple[float, ...]
    body_margin_x: float


def normalize_layout_text(text: str) -> str:
    return " ".join(text.casefold().split())


def semantic_hash(text: str, label: str | None = None) -> str:
    visible = f"{label}\n{text}" if label else text
    clean = " ".join(visible.split())[:80]
    return hashlib.md5(clean.encode("utf-8")).hexdigest()[:8]


def _font_traits(line: LayoutLine) -> tuple[bool, bool, bool]:
    name = line.font.casefold()
    return (
        bool(line.flags & 16) or "bold" in name or "semibold" in name,
        bool(line.flags & 2) or "italic" in name or name.endswith("-it"),
        bool(line.flags & 8)
        or any(token in name for token in ("mono", "courier", "consolas")),
    )


def _marker_parts(line: LayoutLine) -> tuple[str, str, str] | None:
    unordered = _UNORDERED_MARKER_RE.match(line.text)
    if unordered:
        glyph = unordered.group(1)
        return "unordered", "•" if glyph == "\uf0b7" else glyph, unordered.group(2)
    ordered = _ORDERED_MARKER_RE.match(line.text)
    if ordered:
        return "ordered", ordered.group(1), ordered.group(2)
    return None


def _join_reflow_text(parts: list[str]) -> str:
    joined = ""
    for part in parts:
        current = part.strip()
        if not joined:
            joined = current
            continue
        if (
            joined[-1:] in {"-", "\u00ad"}
            and len(joined) >= 2
            and joined[-2].isalpha()
            and current[:1].isalpha()
            and current[:1].islower()
        ):
            joined = joined[:-1] + current
        else:
            joined += " " + current
    return joined


def classify_page_lines(
    lines: list[LayoutLine],
    *,
    body_size: float,
    heading_levels: dict[str, int],
    scene_break_ys: list[float],
    body_margin_x: float | None = None,
    media_tops: tuple[float, ...] = (),
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    prose: list[LayoutLine] = []

    def heading_level_at(index: int) -> int | None:
        line = lines[index]
        bookmark_level = heading_levels.get(normalize_layout_text(line.text))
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
        if bookmark_level is not None:
            return max(2, min(3, int(bookmark_level)))
        # Avoid promoting short sentences, list markers and bold definition labels.
        if _marker_parts(line) or not line.text.strip() or line.text.endswith((".", "!", "?")):
            return None
        bold, italic, mono = _font_traits(line)
        prominent = (
            bold and not italic and not mono and len(line.text.split()) <= 12
            and (index == 0 or previous_gap >= body_size * 1.65)
            and next_gap >= body_size * 1.25
            and (line.size >= body_size * 1.08 or (
                line.size >= body_size * 0.98 and next_gap >= body_size * 1.6
                and abs(lines[index + 1].x - line.x) < body_size
            ))
        )
        if font_heading or prominent:
            return 2 if line.size >= body_size * 1.65 else 3
        return None

    heading_levels_by_line = [heading_level_at(index) for index in range(len(lines))]
    if body_margin_x is None:
        body_candidates = [
            line.x
            for index, line in enumerate(lines)
            if heading_levels_by_line[index] is None
            and line.size <= body_size * 1.3
        ]
        body_margin_x = min(body_candidates, default=min((line.x for line in lines), default=0.0))

    scene_after: set[int] = set()
    scene_coordinates = sorted(set(scene_break_ys))
    for index, (current, following) in enumerate(zip(lines, lines[1:])):
        if current.page != following.page or current.y >= following.y:
            continue
        if any(current.y < coordinate < following.y for coordinate in scene_coordinates):
            scene_after.add(index)

    # Keep original Y positions only until images have been anchored.
    media_after = {
        i for i, (left, right) in enumerate(zip(lines, lines[1:]))
        if any(left.y < top <= right.y for top in media_tops)
    }

    def emit(block: dict, top: float) -> None:
        if media_tops:
            block["_top"] = top
        blocks.append(block)

    def flush_prose() -> None:
        if not prose:
            return
        emit(
            {
                "type": "paragraph",
                "text": _join_reflow_text([item.text for item in prose]),
                "page": prose[0].page,
            }, prose[0].y
        )
        prose.clear()

    def run_can_cross(previous_index: int, next_index: int) -> bool:
        return (
            next_index < len(lines)
            and previous_index not in scene_after
            and previous_index not in media_after
            and lines[previous_index].page == lines[next_index].page
        )

    index = 0
    list_run_open = False
    tolerance = body_size * 0.6
    while index < len(lines):
        if index - 1 in media_after:
            flush_prose()
            list_run_open = False
        if index and index - 1 in scene_after:
            flush_prose()
            emit(
                {
                    "type": "scene_break",
                    "text": "* * *",
                    "page": lines[index - 1].page,
                }, lines[index - 1].y
            )
            list_run_open = False

        line = lines[index]
        heading_level = heading_levels_by_line[index]
        if heading_level is not None:
            flush_prose()
            emit(
                {
                    "type": "heading",
                    "text": line.text.strip(),
                    "level": heading_level,
                    "page": line.page,
                }, line.y
            )
            index += 1
            list_run_open = False
            continue

        # Code has priority over all other non-heading semantic shapes.
        if _font_traits(line)[2]:
            end = index + 1
            while (
                run_can_cross(end - 1, end)
                and heading_levels_by_line[end] is None
                and _font_traits(lines[end])[2]
                and abs(lines[end].x - line.x) <= tolerance
            ):
                end += 1
            if end - index >= 2:
                flush_prose()
                emit(
                    {
                        "type": "code",
                        "text": "\n".join(item.text for item in lines[index:end]),
                        "page": line.page,
                    }, line.y
                )
                index = end
                list_run_open = False
                continue

        marker = _marker_parts(line)
        if marker is not None:
            list_kind, marker_text, item_text = marker
            content_indent = line.content_x or line.x + max(
                body_size, len(marker_text) * body_size * 0.55
            )
            end = index + 1
            while (
                run_can_cross(end - 1, end)
                and heading_levels_by_line[end] is None
                and _marker_parts(lines[end]) is None
                and not _font_traits(lines[end])[2]
                and 0 < lines[end].y - lines[end-1].y <= body_size * 1.95
                and abs(lines[end].x - content_indent) <= tolerance
            ):
                end += 1
            has_hanging_continuation = end > index + 1
            next_is_marker = (
                run_can_cross(index, index + 1)
                and _marker_parts(lines[index + 1]) is not None
            )
            unambiguous = list_kind == "unordered" and marker_text not in {"-", "–", "*", "·"}
            if unambiguous or has_hanging_continuation or next_is_marker or list_run_open:
                flush_prose()
                emit(
                    {
                        "type": "list_item",
                        "list_kind": list_kind,
                        "marker": marker_text,
                        "level": int(
                            max(0.0, line.x - body_margin_x) / (body_size * 2)
                        ),
                        "text": _join_reflow_text(
                            [item_text]
                            + [item.text for item in lines[index + 1 : end]]
                        ),
                        "page": line.page,
                    }, line.y
                )
                index = end
                list_run_open = True
                continue

        # A definition needs an emphasized short label and two consistently
        # indented, ordinary description lines before any boundaries are waived.
        bold, italic, mono = _font_traits(line)
        emphasized_label = (
            (bold or italic)
            and not mono
            and len(line.text.split()) <= 8
            and len(line.text.strip()) <= 80
        )
        definition_end = index + 1
        if emphasized_label and index + 2 < len(lines):
            description_x = lines[index + 1].x
            while definition_end < len(lines):
                candidate = lines[definition_end]
                candidate_bold, candidate_italic, candidate_mono = _font_traits(candidate)
                if (
                    not run_can_cross(definition_end - 1, definition_end)
                    or heading_levels_by_line[definition_end] is not None
                    or _marker_parts(candidate) is not None
                    or candidate_mono
                    or candidate_bold
                    or candidate_italic
                    or candidate.x - line.x < body_size
                    or abs(candidate.x - description_x) > tolerance
                ):
                    break
                definition_end += 1
        if definition_end - index - 1 >= 2:
            flush_prose()
            emit(
                {
                    "type": "definition",
                    "label": line.text.strip(),
                    "text": _join_reflow_text(
                        [item.text for item in lines[index + 1 : definition_end]]
                    ),
                    "page": line.page,
                }, line.y
            )
            index = definition_end
            list_run_open = False
            continue

        # Quotes require a proven two-line indentation run or explicit italic
        # opening/closing quotation punctuation.
        quote_end = index + 1
        if line.x - body_margin_x >= body_size * 2:
            while (
                run_can_cross(quote_end - 1, quote_end)
                and heading_levels_by_line[quote_end] is None
                and _marker_parts(lines[quote_end]) is None
                and not _font_traits(lines[quote_end])[2]
                and abs(lines[quote_end].x - line.x) <= tolerance
            ):
                quote_end += 1
        if quote_end - index < 2:
            quote_end = index + 1
            opens_quote = line.text.lstrip().startswith(('"', "'", "“", "‘"))
            if italic and opens_quote:
                while (
                    run_can_cross(quote_end - 1, quote_end)
                    and heading_levels_by_line[quote_end] is None
                    and _marker_parts(lines[quote_end]) is None
                    and _font_traits(lines[quote_end])[1]
                ):
                    quote_end += 1
                    if lines[quote_end - 1].text.rstrip().endswith(
                        ('"', "'", "”", "’")
                    ):
                        break
                if (
                    quote_end - index < 2
                    or not lines[quote_end - 1].text.rstrip().endswith(
                        ('"', "'", "”", "’")
                    )
                ):
                    quote_end = index + 1
        if quote_end - index >= 2:
            flush_prose()
            emit(
                {
                    "type": "quote",
                    "text": _join_reflow_text(
                        [item.text for item in lines[index:quote_end]]
                    ),
                    "page": line.page,
                }, line.y
            )
            index = quote_end
            list_run_open = False
            continue

        if line.paragraph_break_before or (
            prose and line.size <= body_size * 1.1 and line.y - prose[-1].y > body_size * 2.5
        ):
            flush_prose()
        prose.append(line)
        index += 1
        list_run_open = False

    flush_prose()
    return reindex_blocks(blocks)


def extract_chapter_blocks(
    fragments: list[PageFragment],
    *,
    body_size: float,
    chapter_title: str,
    media_by_page: dict | None = None,
) -> list[dict[str, Any]]:
    """Classify ordered chapter-owned page fragments with local fallback."""
    del chapter_title
    blocks: list[dict[str, Any]] = []
    for fragment in fragments:
        try:
            blocks.extend(
                classify_page_lines(
                    list(fragment.lines),
                    body_size=body_size,
                    heading_levels=fragment.heading_levels,
                    scene_break_ys=list(fragment.scene_break_ys),
                    body_margin_x=fragment.body_margin_x,
                    media_tops=tuple(
                        item["bbox"][1] for item in (media_by_page or {}).get(fragment.page, [])
                        if item.get("bbox")
                    ),
                )
            )
        except Exception:
            logger.error(
                "Structured classification failed on page %s at stage "
                "structured_classification",
                fragment.page,
                exc_info=True,
            )
            for raw_paragraph in fragment.legacy_text.split("\n\n"):
                text = " ".join(raw_paragraph.splitlines()).strip()
                if text:
                    blocks.append(
                        {"type": "paragraph", "text": text, "page": fragment.page}
                    )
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
