"""Focused extraction of meaningful PDF images and table crops."""

import hashlib
import logging
from pathlib import Path

import fitz


MIN_WIDTH_PT = 48.0
MIN_HEIGHT_PT = 32.0
MIN_PAGE_AREA_RATIO = 0.005
TABLE_SCALE = 2.0
TABLE_IMAGE_OVERLAP_RATIO = 0.8

logger = logging.getLogger(__name__)


def safe_media_path(root: Path, filename: str) -> Path:
    """Return a filename contained directly inside the configured root."""
    root = root.resolve()
    if Path(filename).name != filename:
        raise ValueError("Media path escapes configured root")
    candidate = (root / filename).resolve()
    if candidate.parent != root:
        raise ValueError("Media path escapes configured root")
    return candidate


def bbox_overlap_ratio(inner: fitz.Rect, outer: fitz.Rect) -> float:
    """Return the share of ``inner`` covered by ``outer``."""
    intersection = inner & outer
    return 0.0 if inner.get_area() <= 0 else intersection.get_area() / inner.get_area()


def _is_meaningful(rect: fitz.Rect, page_rect: fitz.Rect) -> bool:
    if not rect.is_valid or rect.is_empty:
        return False
    if rect.width < MIN_WIDTH_PT or rect.height < MIN_HEIGHT_PT:
        return False
    if page_rect.get_area() <= 0 or rect.get_area() / page_rect.get_area() < MIN_PAGE_AREA_RATIO:
        return False
    return not (
        rect.x0 <= page_rect.x0 + 1
        and rect.y0 <= page_rect.y0 + 1
        and rect.x1 >= page_rect.x1 - 1
        and rect.y1 >= page_rect.y1 - 1
    )


def _png_from_image_block(block: dict, page, rect: fitz.Rect) -> bytes:
    image_bytes = block.get("image")
    if image_bytes:
        return fitz.Pixmap(image_bytes).tobytes("png")
    return page.get_pixmap(clip=rect, alpha=False).tobytes("png")


def extract_page_media(page, page_number: int, output_dir: Path) -> list[dict]:
    """Return accepted table/image PNG metadata; return [] on page-level failure."""
    created_paths: list[Path] = []
    try:
        page_rect = fitz.Rect(page.rect)
        table_candidates = []
        tables = page.find_tables()
        for table in getattr(tables, "tables", tables):
            bbox = getattr(table, "bbox", None)
            if not bbox:
                continue
            try:
                rect = fitz.Rect(bbox)
            except (AssertionError, TypeError, ValueError):
                continue
            if not _is_meaningful(rect, page_rect):
                continue
            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(TABLE_SCALE, TABLE_SCALE), clip=rect, alpha=False
            )
            table_candidates.append(("table", rect, pixmap.tobytes("png"), pixmap.width, pixmap.height))

        table_rects = [candidate[1] for candidate in table_candidates]
        image_candidates = []
        for block in page.get_text("dict", sort=True).get("blocks", []):
            if block.get("type") != 1 or "bbox" not in block:
                continue
            rect = fitz.Rect(block["bbox"])
            if not _is_meaningful(rect, page_rect):
                continue
            if any(bbox_overlap_ratio(rect, table_rect) >= TABLE_IMAGE_OVERLAP_RATIO for table_rect in table_rects):
                continue
            png = _png_from_image_block(block, page, rect)
            pixmap = fitz.Pixmap(png)
            image_candidates.append(("image", rect, png, pixmap.width, pixmap.height))

        candidates = sorted(
            table_candidates + image_candidates,
            key=lambda candidate: (candidate[1].y0, candidate[1].x0, candidate[0]),
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        media = []
        for page_order, (media_type, rect, png, width, height) in enumerate(candidates):
            path = safe_media_path(output_dir, f"page-{page_number}-{page_order}-{media_type}.png")
            created_paths.append(path)
            path.write_bytes(png)
            media.append(
                {
                    "media_type": media_type,
                    "source_page": page_number,
                    "page_order": page_order,
                    "bbox": tuple(rect),
                    "temporary_file_path": str(path),
                    "width": width,
                    "height": height,
                    "caption": None,
                    "content_hash": hashlib.sha256(png).hexdigest(),
                }
            )
        return media
    except Exception:
        logger.exception("Failed to extract media from page %s", page_number)
        for path in created_paths:
            path.unlink(missing_ok=True)
        return []
