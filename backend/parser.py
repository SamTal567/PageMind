"""
PageMind — PDF Text Extraction & Multi-Tier Chapter Ingestion Engine.

This module provides a robust, production-grade PDF ingestion engine powered by PyMuPDF (`fitz`).
It solves common real-world PDF extraction issues:
  1. **3-Tier Cascade Strategy**:
     - **Tier 1 (TOC Bookmarks)**: Inspects native PDF Table of Contents metadata if present.
     - **Tier 2 (Visual Font-Size & Regex Heuristics)**: Detects headings via typography sizes,
       centered alignment boosts, Roman numerals, and title merging.
     - **Tier 3 (Fail-Safe Fallback)**: Automatically splits long unsegmented books by scene break
       ornaments or 15-page reading blocks.
  2. **Global Font Estimation**: Calculates document-wide body font mode (preventing drift on title pages).
  3. **Spatial + Fingerprint Header/Footer Stripping**: Discards running headers, book titles, and page numbers.
  4. **Drop-Cap Restoration**: Reconstructs large stylized drop-cap initial letters into natural flowing words.
  5. **Deterministic SHA-256 Hashing**: Assigns stable hashes to every paragraph for annotations & RAG bindings.
  6. **Unicode / Mojibake Normalization**: Cleans Windows-1252 misreadings, typographic ligatures, and control characters.
"""
from __future__ import annotations
import hashlib
import logging
import re
import unicodedata
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import List, Dict, Any, Tuple

import fitz  # PyMuPDF library for fast PDF rasterization & text extraction

from pdf_media import MediaBudget, extract_page_media
from structured_content import (
    LayoutLine,
    PageFragment,
    _marker_parts,
    blocks_to_text,
    extract_chapter_blocks,
    normalize_layout_text,
    reindex_blocks,
)

logger = logging.getLogger(__name__)

# ---------- Regex patterns ----------

# ─────────────────────────────────────────────────────────────────────────────
# 1. Regular Expression Matchers
# ─────────────────────────────────────────────────────────────────────────────

# Matches isolated Roman numerals (e.g., "IV", "XII", "XXVIII")
_ROMAN_RE = re.compile(
    r"^\s*(M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))\s*$",
    re.IGNORECASE,
)

# Matches standard chapter/part keywords (e.g. "Chapter 1", "Prologue", "Part Two")
_CHAPTER_RE = re.compile(
    r"^\s*(?:chapter|prologue|epilogue|interlude)\s*(\d+|[ivxlcdm]+|[a-z\-]+)?\s*$|"
    r"^\s*part\s+(\d+|[ivxlcdm]+|[a-z\-]+)\s*$",
    re.IGNORECASE,
)

# Matches stylized spaced-out chapter headings (e.g., "C H A P T E R  O N E", "P R O L O G U E")
_SPACED_CHAPTER_RE = re.compile(
    r"^\s*C\s+H\s+A\s+P\s+T\s+E\s+R\b|"
    r"^\s*P\s+R\s+O\s+L\s+O\s+G\s+U\s+E\b|"
    r"^\s*E\s+P\s+I\s+L\s+O\s+G\s+U\s+E\b|"
    r"^\s*P\s+A\s+R\s+T\b",
    re.IGNORECASE,
)

# Matches bare numbers (e.g. "1", "23") when styled with prominent header font sizes
_BARE_NUMBER_RE = re.compile(r"^\s*(\d{1,3})\s*$")

# Matches typographical scene break separators (e.g. "* * *", "---", "###", "~~~")
_SCENE_BREAK_RE = re.compile(
    r"^[*\-=~_.x#o\s]+$",
    re.IGNORECASE,
)

# Table of Contents filter: skips non-story front/back matter (Copyright, Dedication, Index)
_TOC_SKIP_PATTERNS = re.compile(
    r"^\s*(?:"
    r"copyright|dedication|also\s+by|about\s+the\s+author|acknowledgm|"
    r"table\s+of\s+contents|contents|title\s+page|cover|"
    r"author'?s?\s+note|a\s+note\s+from|disclaimer|"
    r"praise\s+for|reviews|blurb|epigraph|"
    r"front\s+matter|back\s+matter|index|glossary|bibliography|"
    r"newsletter|connect\s+with|follow\s+me|social\s+media"
    r")\b",
    re.IGNORECASE,
)

_TOC_ENGLISH_CHAPTER_NUMBER = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    r"(?:[-\s](?:one|two|three|four|five|six|seven|eight|nine))?)"
)
_TOC_CHAPTER_NUMBER = rf"(?:\d+(?!\.\d)|[ivxlcdm]+|{_TOC_ENGLISH_CHAPTER_NUMBER})"

_TOC_NUMBERED_CHAPTER_RE = re.compile(
    rf"^\s*chapter\s+{_TOC_CHAPTER_NUMBER}\b",
    re.IGNORECASE,
)

_TOC_CHAPTER_BOUNDARY_RE = re.compile(
    rf"^\s*(?:chapter\s+{_TOC_CHAPTER_NUMBER}|prologue|epilogue|interlude)\b",
    re.IGNORECASE,
)


# ─────────────────────────────────────────────────────────────────────────────
# 2. Text Normalization & Mojibake Cleanup
# ─────────────────────────────────────────────────────────────────────────────

def _sanitize_text(text: str) -> str:
    """
    Normalize Unicode text, compose characters (NFC form), and repair common mojibake errors.
    
    Mojibake occurs when UTF-8 strings are erroneously decoded with Windows-1252 or Latin-1
    (e.g., smart quotes becoming `â€™` or em-dashes becoming `â€”`).
    """
    if not text:
        return ""
    
    # Strip null bytes
    text = text.replace("\x00", "")

    # Normalize to Unicode NFC composition
    text = unicodedata.normalize("NFC", text)

    # Common Windows-1252 misreadings mapped to proper Unicode characters
    mojibake_map = {
        "\u00e2\u0080\u0099": "\u2019",   # right single quote / apostrophe
        "\u00e2\u0080\u0098": "\u2018",   # left single quote
        "\u00e2\u0080\u009c": "\u201c",   # left double quote
        "\u00e2\u0080\u009d": "\u201d",   # right double quote
        "\u00e2\u0080\u0094": "\u2014",   # em dash
        "\u00e2\u0080\u0093": "\u2013",   # en dash
        "\u00e2\u0080\u00a6": "\u2026",   # ellipsis
    }
    for bad, good in mojibake_map.items():
        text = text.replace(bad, good)

    # Convert typographical ligatures and non-standard whitespace into standard clean text
    char_map = {
        "\ufb01": "fi",  # fi ligature
        "\ufb02": "fl",  # fl ligature
        "\ufb00": "ff",  # ff ligature
        "\ufb03": "ffi", # ffi ligature
        "\ufb04": "ffl", # ffl ligature
        "\u00a0": " ",   # non-breaking space
        "\u200b": "",    # zero-width space
        "\u200c": "",    # zero-width non-joiner
        "\u200d": "",    # zero-width joiner
        "\ufeff": "",    # byte order mark (BOM)
    }
    for old, new in char_map.items():
        text = text.replace(old, new)

    # Strip remaining non-printable control characters (retaining newlines and tabs)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return text


# Type alias: (y_pos, x_pos, line_text, font_size, bbox_width)
LineTuple = Tuple[float, float, str, float, float]


_REPEATED_SMALL_MEDIA_MAX_PAGE_AREA_RATIO = 0.05


# ─────────────────────────────────────────────────────────────────────────────
# 3. Typography & Heuristic Analysis
# ─────────────────────────────────────────────────────────────────────────────

def _is_chapter_heading(line: str, font_size: float, body_size: float,
                        page_width: float = 0, line_x: float = 0,
                        line_bbox_width: float = 0) -> bool:
    """
    Determine if a line of text is a chapter boundary using structural heuristics:
      - Keyword matching: "Chapter", "Prologue", "Part"
      - Spaced text matching: "C H A P T E R"
      - Roman numerals: "IV", "VII"
      - Font size comparison: Centered text gets a 1.25x threshold; left-aligned text requires 1.4x.
    """
    stripped = line.strip()
    if not stripped:
        return False
    if _SCENE_BREAK_RE.match(stripped):
        return False

    # Explicit chapter/part keywords are always treated as headings
    if _CHAPTER_RE.match(stripped) or _SPACED_CHAPTER_RE.match(stripped):
        return True

    # Standalone Roman numerals (2 to 8 uppercase chars)
    if stripped == stripped.upper() and _ROMAN_RE.match(stripped) and 2 <= len(stripped) <= 8:
        return True

    # Check centered alignment (confidence boost lowers required font threshold to 1.25x)
    font_threshold = 1.4
    if page_width > 0 and line_bbox_width > 0:
        text_center = line_x + (line_bbox_width / 2.0)
        page_center = page_width / 2.0
        is_centered = abs(text_center - page_center) < (page_width * 0.10)
        if is_centered:
            font_threshold = 1.25

    if body_size > 0 and font_size >= body_size * font_threshold:
        # Bare numeric chapter headings like "1", "24"
        if _BARE_NUMBER_RE.match(stripped):
            return True
        # Skip very short fragments (likely drop caps or artifacts)
        if len(stripped) <= 2:
            return False
        # Single ALL-CAPS word — often POV character headers (e.g. "GLYNDON")
        words = stripped.split()
        if len(words) == 1 and stripped == stripped.upper() and stripped.isalpha():
            if not _CHAPTER_RE.match(stripped) and not _ROMAN_RE.match(stripped):
                return False
        return True

    return False


def _estimate_global_body_font_size(doc: fitz.Document) -> float:
    """
    Scan all document pages and determine the global dominant body font size
    weighted by total character frequency.
    """
    sizes: Dict[float, int] = {}
    for page_num in range(len(doc)):
        try:
            page = doc[page_num]
            for block in page.get_text("dict")["blocks"]:
                if block.get("type") != 0:  # 0 = text block
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        sz = round(span["size"], 1)
                        sizes[sz] = sizes.get(sz, 0) + len(span["text"])
        except Exception:
            continue
    return max(sizes, key=sizes.get) if sizes else 12.0


def _extract_layout_lines(page: fitz.Page, page_number: int) -> List[LayoutLine]:
    """Return rich layout lines from one deterministic dict traversal."""
    lines: List[LayoutLine] = []
    source_ordinal = 0
    for block in page.get_text("dict", sort=True)["blocks"]:
        if block.get("type") != 0:
            continue
        for line_obj in block.get("lines", []):
            spans = line_obj.get("spans", [])
            text = "".join(span.get("text", "") for span in spans)
            if text.strip():
                bbox = line_obj["bbox"]
                nonempty_spans = [span for span in spans if span.get("text", "").strip()]
                primary_span = max(
                    nonempty_spans,
                    key=lambda span: len(span.get("text", "")),
                    default={},
                )
                flags = 0
                for span in spans:
                    flags |= int(span.get("flags", 0))
                lines.append(
                    LayoutLine(
                        page=page_number,
                        y=bbox[1],
                        x=bbox[0],
                        width=bbox[2] - bbox[0],
                        text=text.strip(),
                        size=max((span.get("size", 0.0) for span in spans), default=0.0),
                        font=primary_span.get("font", ""),
                        flags=flags,
                        source_ordinal=source_ordinal,
                    )
                )
                source_ordinal += 1
    lines.sort(key=lambda line: (line.y, line.x, line.source_ordinal))
    return _attach_list_markers(lines)


def _attach_list_markers(lines: List[LayoutLine]) -> List[LayoutLine]:
    """PDF producers often place the marker in a separate text object."""
    consumed = set()
    joined = {}
    for i, marker in enumerate(lines):
        if i in consumed:
            continue
        if re.fullmatch(
            r"[•◦▪‣●○■□◆❖➢►✓✔·\uf0b7*–-]|(?:\d{1,3}|[A-Za-z]|[ivxlcdm]+)[.)]|\(\w{1,3}\)", marker.text
        ):
            # Text and glyph can have slightly different baselines/fonts.
            candidates = [
                (j, other) for j in range(max(0,i-3), min(len(lines),i+4))
                if j not in consumed and (other := lines[j]).x > marker.x
                and abs(other.y-marker.y) <= max(other.size,marker.size)*0.55
                and -1 <= other.x-marker.x-marker.width <= other.size*3
            ]
            if candidates:
                j, content = min(candidates, key=lambda pair: pair[1].x)
                consumed.add(j)
                joined.pop(j, None)
                joined[i] = replace(
                    content, text=marker.text + " " + content.text, x=marker.x,
                    width=content.x + content.width - marker.x, content_x=content.x,
                )
                continue
        joined[i] = marker
    return sorted(joined.values(), key=lambda line: (line.y, line.x, line.source_ordinal))


def _extract_lines(page: fitz.Page) -> List[LineTuple]:
    """Return every text line on a page as legacy layout tuples."""
    return [
        (line.y, line.x, line.text, line.size, line.width)
        for line in _extract_layout_lines(page, 0)
    ]


def _adapt_layout_lines(
    raw_lines: List[LayoutLine],
    repaired_lines: List[LineTuple],
    body_size: float,
) -> tuple[List[LayoutLine], Dict[int, LayoutLine], float]:
    left_margin, para_indent, use_indent, line_height = _detect_paragraph_style(
        repaired_lines, body_size
    )
    used_ordinals: set[int] = set()
    adapted: List[LayoutLine] = []
    adapted_by_repaired_index: Dict[int, LayoutLine] = {}
    prev_y: float | None = None
    for repaired_index, (y, x, raw_text, size, width) in enumerate(repaired_lines):
        text = _sanitize_text(raw_text).strip()
        if not text:
            continue
        candidates = [
            line
            for line in raw_lines
            if line.source_ordinal not in used_ordinals
            and abs(line.y - y) < 0.1
            and abs(line.x - x) < 0.1
            and (line.text == raw_text or raw_text.endswith(line.text))
        ]
        candidate = min(candidates, key=lambda line: line.source_ordinal, default=None)
        if candidate is not None:
            used_ordinals.add(candidate.source_ordinal)
        paragraph_break_before = False
        if prev_y is not None and size <= body_size * 1.3:
            if use_indent and abs(round(x) - para_indent) < body_size * 0.6:
                paragraph_break_before = True
            if y - prev_y > line_height * 2.0:
                paragraph_break_before = True
        adapted_line = LayoutLine(
            page=candidate.page if candidate is not None else raw_lines[0].page,
            y=y,
            x=x,
            width=width,
            text=text,
            size=size,
            font=candidate.font if candidate is not None else "",
            flags=candidate.flags if candidate is not None else 0,
            paragraph_break_before=paragraph_break_before,
            source_ordinal=(candidate.source_ordinal if candidate is not None else -1),
            content_x=candidate.content_x if candidate else None,
        )
        adapted.append(adapted_line)
        adapted_by_repaired_index[repaired_index] = adapted_line
        prev_y = y
    return adapted, adapted_by_repaired_index, left_margin


def _strip_headers_footers(lines: List[LineTuple], page_height: float,
                           page_line_fingerprints: Dict[str, int]) -> List[LineTuple]:
    """
    Filter out running headers and footers based on:
      1. Spatial layout: Lines in top 8% or bottom 8% of the page.
      2. Repetition: Marginal lines repeated across at least three pages.
    """
    top_threshold = page_height * 0.08
    bottom_threshold = page_height * 0.92
    result = []
    for y, x, text, size, bw in lines:
        stripped = text.strip()
        
        # Spatial boundary check
        if y < top_threshold or y > bottom_threshold:
            # Preserve if line explicitly matches chapter syntax
            if not _CHAPTER_RE.match(stripped) and not _SPACED_CHAPTER_RE.match(stripped):
                continue

        # Repeated-line fingerprint check
        fingerprint = stripped.lower()
        near_edge = y < page_height * 0.12 or y > page_height * 0.88
        if near_edge and len(fingerprint) > 2 and page_line_fingerprints.get(fingerprint, 0) >= 3:
            if not _CHAPTER_RE.match(stripped):
                continue

        result.append((y, x, text, size, bw))
    return result


def _merge_drop_caps(lines: List[LineTuple], body_size: float) -> List[LineTuple]:
    """
    Detect stylized drop-cap initial letters (e.g. huge 'O' or '"T') and merge
    them with the following body line starting with lowercase letters.
    """
    skip: set = set()
    for i, (y, x, text, size, bw) in enumerate(lines):
        if i in skip:
            continue
        raw = text.strip()
        quote_prefix = ""
        core = raw
        if len(raw) == 2 and raw[0] in ('\u2018', '\u201c', '\u2019', '\u201d', "'", '"'):
            quote_prefix = raw[0]
            core = raw[1]
            
        # Drop-cap must be 1 character with font size > 1.3x body text
        if len(core) != 1 or size <= body_size * 1.3:
            continue
        # Never merge standalone English word "I"
        if core == 'I':
            continue

        # Look ahead for the following body line starting with lowercase
        for j in range(i + 1, min(i + 6, len(lines))):
            if j in skip:
                continue
            jy, jx, jtext, jsize, jbw = lines[j]
            if jsize <= body_size * 1.3 and jtext and jtext[0].islower():
                lines[j] = (jy, jx, quote_prefix + core + jtext, jsize, jbw)
                skip.add(i)
                break

    return [item for i, item in enumerate(lines) if i not in skip]


def compute_para_hash(text: str) -> str:
    """
    Compute a deterministic 8-character hex hash from the first 80 normalized characters
    of a paragraph. Ensures cross-session stability for annotations and visualizer cards.
    """
    clean = " ".join(text.split())[:80]
    return hashlib.md5(clean.encode("utf-8")).hexdigest()[:8]


def extract_paragraphs(chapter_text: str) -> List[Dict[str, Any]]:
    """
    Split a chapter's full text content into individual paragraph records with indices and hashes.
    Returns: [{'index': 0, 'para_hash': '...', 'text': '...'}]
    """
    raw_paras = chapter_text.split("\n\n")
    paragraphs = []
    for raw in raw_paras:
        text = raw.replace("\n", " ").strip()
        if not text:
            continue
        paragraphs.append({
            "index": len(paragraphs),
            "para_hash": compute_para_hash(text),
            "text": text,
        })
    return paragraphs


def _detect_paragraph_style(lines: List[LineTuple], body_size: float):
    """
    Analyze whether a page uses first-line indenting or vertical gap spacing between paragraphs.
    """
    body_xs = []
    body_ys = []
    for y, x, text, size, _bw in lines:
        if size <= body_size * 1.3 and len(text) > 10:
            body_xs.append(round(x))
            body_ys.append(y)

    x_counts = Counter(body_xs)
    common_x = x_counts.most_common(5)
    if len(common_x) >= 2:
        sorted_x = sorted(common_x, key=lambda t: t[0])
        left_margin = sorted_x[0][0]
        para_indent = left_margin
        for xv, cnt in sorted_x[1:]:
            if cnt >= 2 and xv > left_margin + body_size * 0.3:
                para_indent = xv
                break
    elif common_x:
        left_margin = common_x[0][0]
        para_indent = left_margin
    else:
        left_margin = 0
        para_indent = 0

    use_indent = para_indent > left_margin + body_size * 0.3

    if len(body_ys) >= 2:
        gaps = [body_ys[i + 1] - body_ys[i]
                for i in range(len(body_ys) - 1)
                if 0 < body_ys[i + 1] - body_ys[i] < body_size * 3]
        line_height = min(gaps) if gaps else body_size * 1.4
    else:
        line_height = body_size * 1.4

    return left_margin, para_indent, use_indent, line_height


def _has_scene_break_image(page: fitz.Page, page_width: float, page_height: float) -> List[float]:
    """
    Detect small centered ornament graphics used as visual scene breaks.
    """
    break_ys = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 1:  # 1 = image block
            continue
        bbox = block.get("bbox", (0, 0, 0, 0))
        img_width = bbox[2] - bbox[0]
        img_height = bbox[3] - bbox[1]
        img_center_x = (bbox[0] + bbox[2]) / 2.0
        page_center_x = page_width / 2.0
        img_area = img_width * img_height
        page_area = page_width * page_height

        # Small centered image (< 15% page area, within 15% center horizontal axis)
        if (img_area < page_area * 0.15
                and abs(img_center_x - page_center_x) < page_width * 0.15
                and img_height < page_height * 0.1):
            break_ys.append(bbox[1])
    return break_ys


def _fragment_legacy_text(
    lines: List[LayoutLine], scene_break_ys: List[float]
) -> str:
    text = ""
    previous: LayoutLine | None = None
    for line in lines:
        if previous is not None and any(
            previous.y < scene_y < line.y for scene_y in scene_break_ys
        ):
            text += "\n* * *\n"
        if line.paragraph_break_before:
            text += "\n"
        text += line.text + "\n"
        previous = line
    return text.strip()


def _make_fragment(
    page_number: int,
    lines: List[LayoutLine],
    *,
    heading_levels: Dict[str, int],
    scene_break_ys: List[float],
    body_margin_x: float,
) -> PageFragment | None:
    if not lines:
        return None
    return PageFragment(
        page=page_number,
        lines=tuple(lines),
        legacy_text=_fragment_legacy_text(lines, scene_break_ys),
        heading_levels=heading_levels,
        scene_break_ys=tuple(scene_break_ys),
        body_margin_x=body_margin_x,
    )


def _recover_structured_bookmark_lines(
    raw_lines: List[LayoutLine],
    surviving_lines: List[LayoutLine],
    *,
    page_height: float,
    body_size: float,
    heading_levels: Dict[str, int],
) -> List[LayoutLine]:
    """Restore large top-of-page bookmark headings removed by legacy filtering."""
    if not heading_levels:
        return surviving_lines

    present = {
        normalize_layout_text(_sanitize_text(line.text))
        for line in surviving_lines
    }
    recovered = []
    for line in raw_lines:
        text = _sanitize_text(line.text).strip()
        normalized = normalize_layout_text(text)
        if (
            line.y >= page_height * 0.08
            or line.size < body_size * 1.35
            or normalized not in heading_levels
            or normalized in present
        ):
            continue
        recovered.append(
            LayoutLine(
                page=line.page,
                y=line.y,
                x=line.x,
                width=line.width,
                text=text,
                size=line.size,
                font=line.font,
                flags=line.flags,
                source_ordinal=line.source_ordinal,
            )
        )
        present.add(normalized)

    return sorted(
        [*surviving_lines, *recovered],
        key=lambda line: (line.y, line.x, line.source_ordinal),
    )


def _recover_structured_list_lines(
    raw_lines: List[LayoutLine],
    surviving_lines: List[LayoutLine],
    *,
    page_height: float,
    body_size: float,
) -> List[LayoutLine]:
    """Restore a top-zone list marker only when its hanging continuation survived."""
    surviving_by_ordinal = {
        line.source_ordinal: line for line in surviving_lines
    }
    recovered = []
    tolerance = body_size * 0.6
    for index, line in enumerate(raw_lines[:-1]):
        text = _sanitize_text(line.text).strip()
        candidate = LayoutLine(
            page=line.page,
            y=line.y,
            x=line.x,
            width=line.width,
            text=text,
            size=line.size,
            font=line.font,
            flags=line.flags,
            source_ordinal=line.source_ordinal,
        )
        marker = _marker_parts(candidate)
        following = surviving_by_ordinal.get(raw_lines[index + 1].source_ordinal)
        if (
            line.source_ordinal in surviving_by_ordinal
            or line.y >= page_height * 0.08
            or not body_size * 0.8 <= line.size <= body_size * 1.3
            or marker is None
            or following is None
            or following.page != line.page
            or not 0 < following.y - line.y <= body_size * 2
            or _marker_parts(following) is not None
        ):
            continue
        marker_text = marker[1]
        content_indent = line.x + max(
            body_size, len(marker_text) * body_size * 0.55
        )
        if abs(following.x - content_indent) > tolerance:
            continue
        recovered.append(candidate)
        surviving_by_ordinal[line.source_ordinal] = candidate

    return sorted(
        [*surviving_lines, *recovered],
        key=lambda line: (line.y, line.x, line.source_ordinal),
    )


def _fallback_paragraph_blocks(text: str, page: int) -> List[Dict[str, Any]]:
    blocks = []
    for raw_paragraph in text.split("\n\n"):
        paragraph = " ".join(raw_paragraph.splitlines()).strip()
        if paragraph:
            blocks.append({"type": "paragraph", "text": paragraph, "page": page})
    return reindex_blocks(blocks)


def _media_anchor_index(chapter: Dict[str, Any], source_page: int, media_y: float) -> int:
    blocks = chapter.get("blocks")
    if blocks is not None:
        eligible = [
            block["index"]
            for block in blocks
            if block.get("page") is not None and (
                block["page"] < source_page or
                (block["page"] == source_page and block.get("_top", -1) < media_y)
            )
        ]
        return eligible[-1] if eligible else -1
    paragraphs = extract_paragraphs(chapter["text_content"])
    if not paragraphs:
        return -1
    page_end = chapter.get("_page_end_offsets", {}).get(
        source_page, len(chapter["text_content"])
    )
    prefix_index = len(
        extract_paragraphs(chapter["text_content"][:page_end])
    ) - 1
    return min(prefix_index, len(paragraphs) - 1)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Primary Extraction API
# ─────────────────────────────────────────────────────────────────────────────

class PdfInputError(ValueError):
    """An expected import failure that a reader can act on."""


def _open_pdf(path):
    try:
        doc = fitz.open(path)
    except fitz.EmptyFileError:
        error = "This PDF is empty. Choose a file with readable text."
    except fitz.FileDataError:
        error = "Cannot read this PDF. Check the file or try a fresh copy."
    else:
        error = None
    # Leave the PyMuPDF exception scope before cleanup. Its traceback can keep
    # an open handle to the rejected upload on Windows.
    if error:
        raise PdfInputError(error)
    if not doc.is_pdf:
        doc.close()
        raise PdfInputError("This file is not a PDF. Check its file extension.")
    if doc.needs_pass:
        doc.close()
        raise PdfInputError("This PDF needs a password. Choose an unlocked copy.")
    return doc


def extract_chapters(
    pdf_path: str,
    media_output_dir: str | Path | None = None,
    structured_text: bool = False,
) -> List[Dict[str, Any]]:
    """
    Main entry point: Extracts all chapters from a PDF file with complete paragraph formatting.
    
    Executes the 3-Tier Cascade Engine:
      1. Pre-scan & build document font map and repeated line fingerprints.
      2. Tier 1: Check embedded TOC bookmarks (skipping front/back matter).
      3. Tier 2: Perform visual typographic & regex heading extraction with multi-line title merging.
      4. Tier 3: Fail-safe chunking if the document is completely unsegmented.
    
    Returns:
        List of dicts: [{'number': 1, 'title': '...', 'start_page': 1, 'text_content': '...'}]
    """
    with _open_pdf(pdf_path) as doc:
        return _extract_document(doc, media_output_dir, structured_text)


def _extract_document(doc, media_output_dir, structured_text):
    chapters: List[Dict[str, Any]] = []
    page_start_chapter_keys: Dict[int, int] = {}
    next_chapter_key = 0

    # Step 1: Global body font baseline
    body_size = _estimate_global_body_font_size(doc)

    # Step 2: Build repeated-line fingerprints for header/footer detection
    page_line_fingerprints: Dict[str, int] = {}
    for page_num in range(len(doc)):
        page = doc[page_num]
        seen_on_page: set = set()
        for block in page.get_text("dict", sort=True)["blocks"]:
            if block.get("type") != 0:
                continue
            for line_obj in block.get("lines", []):
                text = ""
                for span in line_obj.get("spans", []):
                    text += span["text"]
                fp = text.strip().lower()
                if fp and fp not in seen_on_page:
                    seen_on_page.add(fp)
                    page_line_fingerprints[fp] = page_line_fingerprints.get(fp, 0) + 1

    # Step 3: Check Tier 1 Table of Contents
    toc = doc.get_toc()
    valid_toc = [t for t in toc if t[2] > 0] if toc else []
    complete_toc = list(valid_toc)

    # Pre-extract & cache all pages
    page_texts = {}
    page_media: Dict[int, List[Dict[str, Any]]] = {}
    media_root = Path(media_output_dir) if media_output_dir is not None else None
    media_budget = MediaBudget() if media_root is not None else None
    page_cache = {}  # reused by Tier 2: {page_num: {lines, scene_break_ys, width, height}}
    for page_num in range(len(doc)):
        try:
            page = doc[page_num]
            page_rect = page.rect
            page_height = page_rect.height
            page_width = page_rect.width

            if media_root is not None:
                try:
                    page_media[page_num + 1] = extract_page_media(
                        page, page_num + 1, media_root, budget=media_budget
                    )
                except Exception:
                    page_media[page_num + 1] = []

            raw_layout_lines = _extract_layout_lines(page, page_num + 1)
            raw_lines = [
                (line.y, line.x, line.text, line.size, line.width)
                for line in raw_layout_lines
            ]
            if not raw_lines:
                page_texts[page_num] = ""
                page_cache[page_num] = {
                    "lines": [], "raw_layout_lines": [], "layout_lines": [], "left_margin": 0,
                    "scene_break_ys": [], "width": page_width, "height": page_height,
                }
                continue

            lines = _strip_headers_footers(raw_lines, page_height, page_line_fingerprints)
            if not lines:
                page_texts[page_num] = ""
                page_cache[page_num] = {
                    "lines": [], "raw_layout_lines": raw_layout_lines,
                    "layout_lines": [], "left_margin": 0,
                    "scene_break_ys": [], "width": page_width, "height": page_height,
                }
                continue

            lines = _merge_drop_caps(lines, body_size)
            left_margin, para_indent, use_indent, line_height = _detect_paragraph_style(lines, body_size)
            (
                layout_lines,
                layout_line_by_repaired_index,
                structured_left_margin,
            ) = _adapt_layout_lines(raw_layout_lines, lines, body_size)

            scene_break_ys = _has_scene_break_image(page, page_width, page_height)

            page_cache[page_num] = {
                "lines": lines,
                "raw_layout_lines": raw_layout_lines,
                "layout_lines": layout_lines,
                "layout_line_by_repaired_index": layout_line_by_repaired_index,
                "left_margin": structured_left_margin,
                "scene_break_ys": scene_break_ys,
                "width": page_width,
                "height": page_height,
            }

            page_text = ""
            prev_y: float | None = None
            for y, x, text, size, _bw in lines:
                is_new_para = False
                if prev_y is not None and size <= body_size * 1.3:
                    if use_indent and abs(round(x) - para_indent) < body_size * 0.6:
                        is_new_para = True
                    if y - prev_y > line_height * 2.0:
                        is_new_para = True

                if prev_y is not None:
                    for sby in scene_break_ys:
                        if prev_y < sby < y:
                            page_text += "\n* * *\n"
                            break

                if is_new_para:
                    page_text += "\n"
                page_text += text + "\n"
                prev_y = y

            page_texts[page_num] = page_text.strip()
        except Exception:
            page_texts[page_num] = ""
            page_cache[page_num] = {
                "lines": [], "raw_layout_lines": [], "layout_lines": [], "left_margin": 0,
                "scene_break_ys": [], "width": 0, "height": 0,
            }

    # ─── TIER 1: Use TOC Bookmarks if available ──────────────────────────────
    if valid_toc:
        toc_levels = {item[0] for item in valid_toc}
        numbered_chapters = [
            item for item in valid_toc
            if _TOC_NUMBERED_CHAPTER_RE.match(item[1].strip())
        ]
        filtered_hierarchy = len(toc_levels) > 1 and len(numbered_chapters) >= 2
        if structured_text and not filtered_hierarchy and len(toc_levels) > 1:
            # Named chapters can also have nested bookmarks.
            roots = [item for item in valid_toc if item[0] == min(toc_levels)
                     and not _TOC_SKIP_PATTERNS.match(item[1].strip())]
            if len(roots) >= 2:
                valid_toc = roots
        if filtered_hierarchy:
            chapter_level = max(
                {item[0] for item in numbered_chapters},
                key=lambda level: (
                    sum(item[0] == level for item in numbered_chapters),
                    -level,
                ),
            )
            valid_toc = [
                item for item in valid_toc
                if item[0] == chapter_level
                and _TOC_CHAPTER_BOUNDARY_RE.match(item[1].strip())
            ]

        valid_toc.sort(key=lambda x: x[2])
        toc_by_page = {}
        toc_marker_by_page = {}
        for item in valid_toc:
            p = item[2]
            title = item[1].strip()
            if _TOC_SKIP_PATTERNS.match(title):
                continue
            if p not in toc_by_page:
                toc_by_page[p] = title
                toc_marker_by_page[p] = item

        selected_marker_ids = {id(item) for item in toc_marker_by_page.values()}

        def descendant_heading_metadata(
            marker,
        ) -> tuple[Dict[str, int], Dict[int, Dict[str, int]]]:
            marker_index = next(
                index for index, item in enumerate(complete_toc) if item is marker
            )
            descendants = []
            for item in complete_toc[marker_index + 1:]:
                if id(item) in selected_marker_ids:
                    break
                if item[0] > marker[0]:
                    descendants.append(item)
            if not descendants:
                return {}, {}
            first_depth = descendants[0][0]
            levels = {}
            levels_by_page: Dict[int, Dict[str, int]] = {}
            for item in descendants:
                normalized = normalize_layout_text(_sanitize_text(item[1]))
                level = 2 if item[0] == first_depth else 3
                levels[normalized] = level
                levels_by_page.setdefault(item[2], {})[normalized] = level
            return levels, levels_by_page

        current_chap = None
        for page_num in range(len(doc)):
            p = page_num + 1
            if p in toc_by_page or current_chap is None:
                if current_chap and current_chap["text_content"].strip():
                    chapters.append(current_chap)
                title = toc_by_page.get(
                    p,
                    "Front Matter" if filtered_hierarchy else f"Section {len(chapters)+1}",
                )
                if p in toc_marker_by_page:
                    heading_levels, heading_levels_by_page = descendant_heading_metadata(
                        toc_marker_by_page[p]
                    )
                else:
                    heading_levels, heading_levels_by_page = {}, {}
                current_chap = {
                    "number": len(chapters) + 1,
                    "title": title,
                    "start_page": p,
                    "text_content": "",
                    "_media_key": next_chapter_key,
                    "_page_end_offsets": {},
                    "_heading_positions": {},
                    "_structured_fragments": [],
                    "_heading_levels": heading_levels,
                    "_heading_levels_by_page": heading_levels_by_page,
                }
                next_chapter_key += 1
            page_start_chapter_keys[p] = current_chap["_media_key"]
            if page_texts[page_num]:
                current_chap["text_content"] += page_texts[page_num] + "\n\n"
            cached = page_cache[page_num]
            owned_lines = list(cached.get("layout_lines", []))
            if structured_text:
                owned_lines = _recover_structured_bookmark_lines(
                    cached.get("raw_layout_lines", []),
                    owned_lines,
                    page_height=cached.get("height", 0),
                    body_size=body_size,
                    heading_levels=current_chap["_heading_levels_by_page"].get(p, {}),
                )
                owned_lines = _recover_structured_list_lines(
                    cached.get("raw_layout_lines", []),
                    owned_lines,
                    page_height=cached.get("height", 0),
                    body_size=body_size,
                )
            if p == current_chap["start_page"]:
                title_key = normalize_layout_text(_sanitize_text(current_chap["title"]))
                for line_index, line in enumerate(owned_lines):
                    if normalize_layout_text(line.text) == title_key:
                        del owned_lines[line_index]
                        break
            fragment = _make_fragment(
                p,
                owned_lines,
                heading_levels=current_chap["_heading_levels_by_page"].get(p, {}),
                scene_break_ys=cached.get("scene_break_ys", []),
                body_margin_x=cached.get("left_margin", 0),
            )
            if fragment is not None:
                current_chap["_structured_fragments"].append(fragment)
            current_chap["_page_end_offsets"][p] = len(current_chap["text_content"])

        if current_chap and current_chap["text_content"].strip():
            chapters.append(current_chap)

    else:
        # ─── TIER 2: Visual Font-Size & Regex Heading Detection ─────────────
        current = None
        last_heading_page = -1

        for page_num in range(len(doc)):
            p = page_num + 1
            if current is not None:
                page_start_chapter_keys[p] = current["_media_key"]
                current["_page_end_offsets"][p] = len(current["text_content"])

            # Reuse cached page data from pre-scan (eliminates double extraction)
            cached = page_cache.get(page_num, {})
            lines = cached.get("lines", [])
            if not lines:
                continue
            page_width = cached.get("width", 0)
            scene_break_ys = cached.get("scene_break_ys", [])
            layout_line_by_repaired_index = cached.get(
                "layout_line_by_repaired_index", {}
            )
            owned_layout_lines: List[LayoutLine] = []
            structured_title_indices: set[int] = set()

            def flush_owned_fragment() -> None:
                if current is None or not owned_layout_lines:
                    return
                fragment = _make_fragment(
                    p,
                    list(owned_layout_lines),
                    heading_levels={},
                    scene_break_ys=scene_break_ys,
                    body_margin_x=cached.get("left_margin", 0),
                )
                if fragment is not None:
                    current["_structured_fragments"].append(fragment)
                owned_layout_lines.clear()

            left_margin, para_indent, use_indent, line_height = _detect_paragraph_style(lines, body_size)

            heading_count = sum(1 for _, _, t, s, _ in lines if _CHAPTER_RE.match(t.strip()))
            is_toc_page = heading_count > 4

            prev_y = None
            for idx, (y, x, text, size, bw) in enumerate(lines):
                line_bbox_width = bw
                # Once the chapter body has begun, a large line inside the page
                # is a section heading unless it has an explicit chapter marker.
                explicit = (_CHAPTER_RE.match(text) or _SPACED_CHAPTER_RE.match(text)
                            or _BARE_NUMBER_RE.match(text) or _ROMAN_RE.match(text))
                if structured_text and idx in structured_title_indices:
                    continue
                inside_body = structured_text and idx > 0 and not explicit and bool(owned_layout_lines)
                adapted_line = layout_line_by_repaired_index.get(idx)
                is_item = structured_text and adapted_line and _marker_parts(adapted_line)
                if not (inside_body or is_toc_page or is_item) and _is_chapter_heading(
                    text, size, body_size, page_width=page_width, line_x=x,
                    line_bbox_width=line_bbox_width,
                ):
                    stripped = text.strip()
                    is_subtitle = False
                    if (current is not None
                            and (not structured_text or not current["text_content"].strip())
                            and page_num - last_heading_page <= 1
                            and len(stripped) < 40
                            and not _CHAPTER_RE.match(stripped)
                            and not _SPACED_CHAPTER_RE.match(stripped)
                            and not _BARE_NUMBER_RE.match(stripped)):
                        is_subtitle = True

                    if is_subtitle:
                        current["title"] = current["title"] + " — " + stripped
                        structured_title_indices.add(idx)
                        prev_y = y
                        continue

                    if current is not None:
                        flush_owned_fragment()
                        chapters.append(current)

                    title = stripped
                    if _BARE_NUMBER_RE.match(title):
                        title = f"Chapter {title}"
                    if _SPACED_CHAPTER_RE.match(title):
                        title = re.sub(r'(?<=\b\w)\s(?=\w\b)', '', title)
                        title = re.sub(r'\s{2,}', ' ', title).strip()
                        title = re.sub(r'\s*-\s*', '-', title)
                        title = title.title()

                    current = {
                        "number": len(chapters) + 1,
                        "title": title,
                        "start_page": page_num + 1,
                        "text_content": "",
                        "_media_key": next_chapter_key,
                        "_page_end_offsets": {p: 0},
                        "_heading_positions": {p: [(y, next_chapter_key)]},
                        "_structured_fragments": [],
                    }
                    next_chapter_key += 1
                    page_start_chapter_keys.setdefault(p, current["_media_key"])
                    last_heading_page = page_num

                    # Look ahead to merge multi-line titles
                    for peek_offset in range(1, 3):
                        peek_idx = idx + peek_offset
                        if peek_idx >= len(lines):
                            break
                        peek_y, peek_x, peek_text, peek_size, _peek_bw = lines[peek_idx]
                        peek_stripped = peek_text.strip()
                        if (peek_size >= body_size * 1.2
                                and len(peek_stripped) < 60
                                and not _CHAPTER_RE.match(peek_stripped)
                                and not _BARE_NUMBER_RE.match(peek_stripped)
                                and peek_y - y < body_size * 4):
                            current["title"] = current["title"] + " — " + peek_stripped
                            structured_title_indices.add(peek_idx)
                        else:
                            break

                    prev_y = y
                    continue

                if current is None:
                    current = {
                        "number": 1,
                        "title": "Chapter 1",
                        "start_page": page_num + 1,
                        "text_content": "",
                        "_media_key": next_chapter_key,
                        "_page_end_offsets": {p: 0},
                        "_heading_positions": {},
                        "_structured_fragments": [],
                    }
                    next_chapter_key += 1
                    page_start_chapter_keys.setdefault(p, current["_media_key"])

                if prev_y is not None:
                    for sby in scene_break_ys:
                        if prev_y < sby < y:
                            current["text_content"] += "\n* * *\n"
                            break

                is_new_para = False
                if prev_y is not None and size <= body_size * 1.3:
                    if use_indent and abs(round(x) - para_indent) < body_size * 0.6:
                        is_new_para = True
                    if y - prev_y > line_height * 2.0:
                        is_new_para = True

                if is_new_para:
                    current["text_content"] += "\n"
                current["text_content"] += text + "\n"
                current["_page_end_offsets"][p] = len(current["text_content"])
                if idx not in structured_title_indices and adapted_line is not None:
                    owned_layout_lines.append(adapted_line)
                prev_y = y

            flush_owned_fragment()

        if current is not None:
            chapters.append(current)

    # Filter out empty chapter chunks
    chapters = [c for c in chapters if c["text_content"].strip()]
    for i, c in enumerate(chapters):
        c["number"] = i + 1

    # ─── TIER 3: Fallback Chunking for Unsegmented PDFs ──────────────────────
    if not chapters or (len(chapters) == 1 and len(chapters[0]["text_content"]) > 30000):
        text = chapters[0]["text_content"] if chapters else "\n\n".join(page_texts.values())
        parts = re.split(r'\n\s*\*\s*\*\s*\*\s*\n|\n\s*---+\s*\n', text)

        new_chapters = []
        if len(parts) > 2 and not structured_text:
            total_pages = len(doc)
            total_len = max(len(text), 1)
            char_offset = 0
            for i, part in enumerate(parts):
                if part.strip():
                    est_page = max(1, int((char_offset / total_len) * total_pages) + 1)
                    new_chapters.append({
                        "number": len(new_chapters) + 1,
                        "title": f"Section {len(new_chapters) + 1}",
                        "start_page": est_page,
                        "text_content": part.strip(),
                        "_page_end_offsets": {},
                        "_heading_positions": {},
                    })
                char_offset += len(part) + 5
        else:
            chunk_text = ""
            start_p = 1
            for p_num in range(len(doc)):
                chunk_text += page_texts.get(p_num, "") + "\n\n"
                if (p_num + 1) % 15 == 0 or p_num == len(doc) - 1:
                    if chunk_text.strip():
                        new_chapters.append({
                            "number": len(new_chapters) + 1,
                            "title": f"Section {len(new_chapters) + 1} (Pages {start_p}-{p_num+1})",
                            "start_page": start_p,
                            "_structured_fragments": [
                                fragment for n in range(start_p-1, p_num+1)
                                if (fragment := _make_fragment(
                                    n+1, page_cache[n]["layout_lines"], heading_levels={},
                                    scene_break_ys=page_cache[n]["scene_break_ys"],
                                    body_margin_x=page_cache[n]["left_margin"],
                                )) is not None
                            ] if structured_text else [],
                            "text_content": chunk_text.strip(),
                            "_page_end_offsets": {},
                            "_heading_positions": {},
                        })
                    chunk_text = ""
                    start_p = p_num + 2

        if new_chapters:
            chapters = new_chapters
            page_start_chapter_keys = {}
            next_chapter_key = 0
            for chapter_index, chapter in enumerate(chapters):
                chapter["_media_key"] = next_chapter_key
                next_chapter_key += 1
                range_start = max(1, chapter["start_page"])
                if chapter_index + 1 < len(chapters):
                    range_end = max(
                        range_start,
                        chapters[chapter_index + 1]["start_page"] - 1,
                    )
                else:
                    range_end = len(doc)
                range_end = min(len(doc), range_end)
                page_weights = [
                    max(len(page_texts.get(page_number - 1, "")), 1)
                    for page_number in range(range_start, range_end + 1)
                ]
                total_weight = max(sum(page_weights), 1)
                cumulative_weight = 0
                for page_number, page_weight in zip(
                    range(range_start, range_end + 1), page_weights
                ):
                    cumulative_weight += page_weight
                    page_start_chapter_keys[page_number] = chapter["_media_key"]
                    chapter["_page_end_offsets"][page_number] = round(
                        len(chapter["text_content"])
                        * cumulative_weight
                        / total_weight
                    )

    # Normalize Unicode on all extracted content
    for c in chapters:
        raw_text = c["text_content"]
        normalized_offsets = {
            page_number: len(_sanitize_text(raw_text[:page_end_offset]).strip())
            for page_number, page_end_offset in c.get("_page_end_offsets", {}).items()
        }
        c["text_content"] = _sanitize_text(raw_text).strip()
        c["title"] = _sanitize_text(c["title"]).strip()
        c["_page_end_offsets"] = normalized_offsets

    if structured_text:
        for chapter in chapters:
            chapter["word_count"] = len(chapter["text_content"].split())
            fragments = chapter.get("_structured_fragments", [])
            blocks = extract_chapter_blocks(
                fragments,
                body_size=body_size,
                chapter_title=chapter["title"],
                media_by_page=page_media,
            )
            if not blocks and chapter["text_content"]:
                blocks = _fallback_paragraph_blocks(
                    chapter["text_content"], chapter["start_page"]
                )
            chapter["blocks"] = blocks
            chapter["text_content"] = blocks_to_text(blocks)

    if media_root is not None:
        hash_pages: Dict[str, set[int]] = {}
        for page_number, items in page_media.items():
            for item in items:
                if item.get("media_type") == "image" and item.get("content_hash"):
                    hash_pages.setdefault(item["content_hash"], set()).add(page_number)

        for page_number, items in page_media.items():
            page_width = page_cache.get(page_number - 1, {}).get("width", 0)
            page_height = page_cache.get(page_number - 1, {}).get("height", 0)
            page_area = page_width * page_height
            filtered_items = []
            for item in items:
                bbox = item.get("bbox", (0, 0, 0, 0))
                bbox_area = max(0, bbox[2] - bbox[0]) * max(0, bbox[3] - bbox[1])
                repeated_across_pages = len(hash_pages.get(item.get("content_hash"), set())) > 1
                is_small_image = (
                    item.get("media_type") == "image"
                    and page_area > 0
                    and bbox_area / page_area <= _REPEATED_SMALL_MEDIA_MAX_PAGE_AREA_RATIO
                )
                if repeated_across_pages and is_small_image:
                    try:
                        Path(item["temporary_file_path"]).unlink(missing_ok=True)
                    except OSError:
                        logger.warning(
                            "Could not remove filtered repeated media file %s",
                            item["temporary_file_path"],
                        )
                    continue
                filtered_items.append(item)
            page_media[page_number] = filtered_items

        chapters_by_key = {c["_media_key"]: c for c in chapters}
        for chapter in chapters:
            chapter["media"] = []

        for page_number in sorted(page_media):
            for item in sorted(
                page_media[page_number], key=lambda media: media.get("page_order", 0)
            ):
                media_y = item.get("bbox", (0, 0, 0, 0))[1]
                preceding_headings = []
                for chapter in chapters:
                    for heading_y, chapter_key in chapter.get(
                        "_heading_positions", {}
                    ).get(page_number, []):
                        if heading_y <= media_y:
                            preceding_headings.append((heading_y, chapter_key))

                if preceding_headings:
                    target_key = max(preceding_headings, key=lambda value: value[0])[1]
                else:
                    target_key = page_start_chapter_keys.get(page_number)

                target = chapters_by_key.get(target_key)
                if target is None:
                    eligible = [
                        chapter
                        for chapter in chapters
                        if chapter["start_page"] <= page_number
                    ]
                    target = eligible[-1] if eligible else (chapters[0] if chapters else None)
                if target is None:
                    continue

                anchored_item = dict(item)
                anchored_item["after_para_index"] = _media_anchor_index(
                    target, page_number, media_y
                )
                target["media"].append(anchored_item)

    for chapter in chapters:
        for block in chapter.get("blocks", []):
            block.pop("_top", None)
        for key in [key for key in chapter if key.startswith("_")]:
            del chapter[key]

    return chapters


def detect_title_author(pdf_path: str) -> Dict[str, str | None]:
    """
    Extract book title and author from embedded PDF metadata or filesystem filename fallback.
    """
    with _open_pdf(pdf_path) as doc:
        meta = doc.metadata or {}
    title = meta.get("title") or Path(pdf_path).stem.replace("_", " ").title()
    author = meta.get("author") or None
    
    if title:
        title = _sanitize_text(title)
    if author:
        author = _sanitize_text(author)
    return {"title": title, "author": author}
