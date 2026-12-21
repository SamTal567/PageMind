"""Focused extraction of meaningful PDF images and table crops."""

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

import fitz


MIN_WIDTH_PT = 48.0
MIN_HEIGHT_PT = 32.0
MIN_PAGE_AREA_RATIO = 0.005
TABLE_SCALE = 2.0
TABLE_IMAGE_OVERLAP_RATIO = 0.8
EDGE_BAND_RATIO = 0.08


@dataclass
class MediaBudget:
    """Shared limits that bound decoded and stored media across a document."""

    max_item_pixels: int = 25_000_000
    max_item_bytes: int = 16 * 1024 * 1024
    max_page_items: int = 24
    max_page_bytes: int = 32 * 1024 * 1024
    max_document_items: int = 1_000
    max_document_bytes: int = 512 * 1024 * 1024
    document_items: int = 0
    document_bytes: int = 0

    def can_accept(self, width: int, height: int, byte_count: int,
                   page_items: int, page_bytes: int) -> bool:
        return (
            width > 0
            and height > 0
            and width * height <= self.max_item_pixels
            and byte_count <= self.max_item_bytes
            and page_items < self.max_page_items
            and page_bytes + byte_count <= self.max_page_bytes
            and self.document_items < self.max_document_items
            and self.document_bytes + byte_count <= self.max_document_bytes
        )

    def reserve(self, byte_count: int) -> None:
        self.document_items += 1
        self.document_bytes += byte_count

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


def _is_edge_band_decoration(rect: fitz.Rect, page_rect: fitz.Rect) -> bool:
    """Reject image ornaments wholly contained in a narrow header/footer band."""
    band_height = page_rect.height * EDGE_BAND_RATIO
    return (
        rect.y1 <= page_rect.y0 + band_height
        or rect.y0 >= page_rect.y1 - band_height
    )


def _best_effort_unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not remove partial PDF media file %s", path)


def _png_from_image_block(block: dict, page, rect: fitz.Rect) -> bytes:
    image_bytes = block.get("image")
    if image_bytes:
        pix = fitz.Pixmap(image_bytes)
        if pix.colorspace and pix.colorspace.n == 4:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        return pix.tobytes("png")
    return page.get_pixmap(clip=rect, alpha=False).tobytes("png")


def extract_page_media(page, page_number: int, output_dir: Path,
                       budget: MediaBudget | None = None) -> list[dict]:
    """Return accepted table/image PNG metadata; return [] on page-level failure."""
    budget = budget or MediaBudget()
    created_paths: list[Path] = []
    try:
        page_rect = fitz.Rect(page.rect)
        table_candidates = []
        candidate_limit = min(
            budget.max_page_items,
            max(0, budget.max_document_items - budget.document_items),
        )
        try:
            tables = page.find_tables()
        except Exception:
            logger.warning("Table detection failed on page %s", page_number, exc_info=True)
            tables = []
        for table in getattr(tables, "tables", tables):
            if len(table_candidates) >= candidate_limit:
                break
            try:
                bbox = getattr(table, "bbox", None)
                if not bbox:
                    continue
                rect = fitz.Rect(bbox)
                expected_pixels = int(rect.width * TABLE_SCALE) * int(rect.height * TABLE_SCALE)
                if not _is_meaningful(rect, page_rect) or expected_pixels > budget.max_item_pixels:
                    continue
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(TABLE_SCALE, TABLE_SCALE), clip=rect, alpha=False
                )
                table_candidates.append(
                    ("table", rect, pixmap.tobytes("png"), pixmap.width, pixmap.height)
                )
            except Exception:
                logger.warning("Skipping malformed table candidate on page %s", page_number, exc_info=True)

        table_rects = [candidate[1] for candidate in table_candidates]
        image_candidates = []
        try:
            blocks = page.get_text("dict", sort=True).get("blocks", [])
        except Exception:
            logger.warning("Image block discovery failed on page %s", page_number, exc_info=True)
            blocks = []
        has_text = any(b.get("type") == 0 and b.get("lines") for b in blocks)
        for block in blocks:
            if len(table_candidates) + len(image_candidates) >= candidate_limit:
                break
            try:
                if block.get("type") != 1 or "bbox" not in block:
                    continue
                rect = fitz.Rect(block["bbox"])
                # A full-bleed page without text may be a cover or illustrated insert.
                plate = not has_text and rect.contains(page_rect) and rect.get_area() > 0
                if not plate and (not _is_meaningful(rect, page_rect) or _is_edge_band_decoration(rect, page_rect)):
                    continue
                if any(
                    bbox_overlap_ratio(rect, table_rect) >= TABLE_IMAGE_OVERLAP_RATIO
                    for table_rect in table_rects
                ):
                    continue
                declared_width = int(block.get("width") or 0)
                declared_height = int(block.get("height") or 0)
                if (
                    declared_width > 0
                    and declared_height > 0
                    and declared_width * declared_height > budget.max_item_pixels
                ):
                    continue
                image_bytes = block.get("image")
                if image_bytes and len(image_bytes) > budget.max_item_bytes:
                    continue
                png = _png_from_image_block(block, page, rect)
                pixmap = fitz.Pixmap(png)
                if pixmap.width * pixmap.height > budget.max_item_pixels:
                    continue
                image_candidates.append(("image", rect, png, pixmap.width, pixmap.height))
            except Exception:
                logger.warning("Skipping malformed image candidate on page %s", page_number, exc_info=True)

        # Charts and line drawings have no raster image block. Render only
        # substantial clusters with multiple paths, avoiding tables and frames.
        remaining = candidate_limit - len(table_candidates) - len(image_candidates)
        if remaining > 0 and hasattr(page, "cluster_drawings"):
            try:
                drawings = page.get_drawings()
                occupied = table_rects + [candidate[1] for candidate in image_candidates]
                clusters = page.cluster_drawings(drawings=drawings) if 0 < len(drawings) <= 1500 else []
                for rect in clusters:
                    if not remaining:
                        break
                    if not _is_meaningful(rect, page_rect) or _is_edge_band_decoration(rect, page_rect):
                        continue
                    if rect.get_area() > page_rect.get_area() * .8 or rect.get_area()*4 > budget.max_item_pixels:
                        continue
                    if any(rect.intersects(existing) for existing in occupied):
                        continue
                    paths = [d for d in drawings if rect.contains(d["rect"])]
                    if sum(len(d["items"]) for d in paths) < 4:
                        continue
                    crop = (rect + (-2, -2, 2, 2)) & page_rect
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=crop, alpha=False)
                    image_candidates.append(("image", crop, pix.tobytes("png"), pix.width, pix.height))
                    remaining -= 1
            except Exception:
                logger.warning("Skipping vector figures on page %s", page_number, exc_info=True)

        candidates = sorted(
            table_candidates + image_candidates,
            key=lambda candidate: (candidate[1].y0, candidate[1].x0, candidate[0]),
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        media = []
        page_bytes = 0
        for media_type, rect, png, width, height in candidates:
            if not budget.can_accept(width, height, len(png), len(media), page_bytes):
                continue
            page_order = len(media)
            path = safe_media_path(output_dir, f"page-{page_number}-{page_order}-{media_type}.png")
            created_paths.append(path)
            try:
                path.write_bytes(png)
            except Exception:
                _best_effort_unlink(path)
                created_paths.remove(path)
                logger.warning("Skipping unwritable media candidate on page %s", page_number, exc_info=True)
                continue
            budget.reserve(len(png))
            page_bytes += len(png)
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
            _best_effort_unlink(path)
        return []
