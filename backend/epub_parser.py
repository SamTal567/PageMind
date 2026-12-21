"""Local EPUB 2/3 ingestion. Never extract the archive or serve its markup."""
from hashlib import sha256
from html.entities import name2codepoint
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

import pymupdf
from pdf_media import MediaBudget
from structured_content import blocks_to_text, reindex_blocks


class EpubError(ValueError):
    pass


def _tag(node):
    return node.tag.rsplit("}", 1)[-1].lower()


def _text(node):
    return " ".join("".join(node.itertext()).split())


def _resolve(base, href):
    """Resolve package-relative URLs only, including percent-encoded filenames."""
    url = urlsplit(href)
    path = unquote(url.path)
    if not path or url.scheme or url.netloc or path.startswith("/") or "\\" in path:
        return ""
    name = posixpath.normpath(posixpath.join(posixpath.dirname(base), path))
    return "" if name == ".." or name.startswith("../") else name


class Publication:
    def __init__(self, archive, output):
        self.archive = archive
        self.output = Path(output)
        self.budget = MediaBudget()
        self.remaining = 256 * 1024**2
        self.remaining_blocks = 200_000
        if len(archive.infolist()) > 10000:
            raise EpubError("This EPUB contains too many files.")
        if "mimetype" in archive.NameToInfo and self.read("mimetype", 128).strip() != b"application/epub+zip":
            raise EpubError("Choose an EPUB book.")
        if any(info.flag_bits & 1 for info in archive.infolist()):
            raise EpubError("Encrypted EPUBs are unsupported. Choose a DRM-free book.")

    def read(self, name, limit):
        info = self.archive.getinfo(name)
        if info.file_size > min(self.remaining, limit):
            raise EpubError("This EPUB exceeds the import size limit.")
        self.remaining -= info.file_size
        return self.archive.read(info)

    def xml(self, name):
        data = self.read(name, 8 * 1024**2)
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            data = data.decode("utf-16")
        else:
            data = data.decode("utf-8-sig")
        if "<!ENTITY" in data.upper() or "\x00" in data:
            raise EpubError("Unsupported XML declarations in EPUB.")

        # EPUB 2 books often use HTML entities without a local DTD.
        def entity(match):
            code = name2codepoint.get(match[1])
            return f"&#{code};" if code else match[0]

        return ET.fromstring(re.sub(r"&([A-Za-z][A-Za-z0-9]+);", entity, data))

    def image(self, name, number, order, anchor, caption, used):
        if not name or name not in self.archive.NameToInfo:
            return None
        budget = self.budget
        if order >= budget.max_page_items or budget.document_items >= budget.max_document_items:
            return None
        if self.archive.getinfo(name).file_size > budget.max_item_bytes:
            return None
        data = self.read(name, budget.max_item_bytes)
        if not data.startswith((b"\x89PNG", b"\xff\xd8", b"GIF8", b"RIFF")):
            return None
        try:
            # Check dimensions before decoding. PyMuPDF 1.28 image_profile rejects bytes.
            image = pymupdf.mupdf.fz_new_image_from_buffer(pymupdf.JM_BufferFromBytes(data))
            if image.w() * image.h() > budget.max_item_pixels:
                return None
            pix = pymupdf.Pixmap(data)
            if pix.colorspace and pix.colorspace.n == 4:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            png = pix.tobytes("png")
        except Exception:
            return None
        if not budget.can_accept(pix.width, pix.height, len(png), order, used):
            return None
        file = self.output / f"illustration-{number}-{order}.png"
        file.write_bytes(png)
        budget.reserve(len(png))
        # Media storage requires a positive source position. EPUB text has no page.
        return dict(media_type="image", source_page=number, page_order=order,
                    after_para_index=anchor, bbox=(0, 0, pix.width, pix.height),
                    temporary_file_path=str(file), width=pix.width, height=pix.height,
                    content_hash=sha256(png).hexdigest(), caption=caption or None)

    def chapter(self, name, number, label):
        root = self.xml(name)
        body = next((n for n in root.iter() if _tag(n) == "body"), None)
        if body is None:
            raise EpubError("An EPUB chapter has no readable body.")
        blocks, media, buffer = [], [], []
        start_bytes = self.budget.document_bytes
        title = ""
        headings = {"h1", "h2", "h3", "h4", "h5", "h6"}

        def flush():
            text = " ".join("".join(buffer).split())
            buffer.clear()
            if text:
                blocks.append(dict(type="paragraph", text=text))

        def visit(node, depth=0, list_depth=0, item=None):
            nonlocal title
            if len(blocks) > self.remaining_blocks:
                raise EpubError("This EPUB contains too many text blocks.")
            if depth > 100:
                raise EpubError("EPUB nesting is too deep.")
            tag = _tag(node)
            if tag in {"script", "style", "nav", "iframe", "object", "audio", "video"} or "hidden" in node.attrib:
                return
            if tag in headings:
                flush()
                text = _text(node)
                if text and not title and not blocks:
                    title = text
                elif text:
                    blocks.append(dict(type="heading", text=text, level=2 if tag in {"h1", "h2"} else 3))
                return
            if tag in {"img", "image"}:
                flush()
                src = node.get("src") or node.get("href") or node.get("{http://www.w3.org/1999/xlink}href", "")
                alt = node.get("alt", "").strip()
                img = self.image(_resolve(name, src), number, len(media), len(blocks) - 1, alt,
                                 self.budget.document_bytes - start_bytes)
                if img:
                    media.append(img)
                elif alt:
                    blocks.append(dict(type="paragraph", text=alt))
                return
            if tag == "hr":
                flush()
                blocks.append(dict(type="scene_break", text="* * *"))
                return
            if tag in {"ol", "ul"}:
                flush()
                ordered = tag == "ol"
                start = node.get("start", "1")
                index = int(start) if start.isdecimal() and len(start) <= 9 else 1
                for child in node:
                    if _tag(child) == "li":
                        marker = f"{index}." if ordered else "•"
                        visit(child, depth + 1, list_depth + 1, ("ordered" if ordered else "unordered", marker))
                        index += 1
                return
            if tag == "pre":
                flush()
                code = "".join(node.itertext()).strip()
                if code:
                    blocks.append(dict(type="code", text=code))
                return
            if tag in {"br", "td", "th"}:
                buffer.append(" ")
            separate = tag in {"p", "div", "section", "article", "li", "blockquote", "tr", "figcaption", "dt", "dd"}
            if separate:
                flush()
            start = len(blocks)
            buffer.append(node.text or "")
            for child in node:
                visit(child, depth + 1, list_depth)
                buffer.append(child.tail or "")
            if separate:
                flush()
            if item and len(blocks) > start and blocks[start]["type"] == "paragraph":
                blocks[start].update(type="list_item", list_kind=item[0], marker=item[1], level=list_depth - 1)
            if tag == "blockquote":
                for block in blocks[start:]:
                    if block["type"] == "paragraph":
                        block["type"] = "quote"

        visit(body)
        flush()
        if not blocks and title:
            blocks.append(dict(type="paragraph", text=title))
        self.remaining_blocks -= len(blocks)
        fallback = next((_text(n) for n in root.iter() if _tag(n) == "title"), "")
        return dict(title=title or label or fallback, has_heading=bool(title),
                    start_page=0, blocks=reindex_blocks(blocks), text_content=blocks_to_text(blocks), media=media)

    def parse(self):
        container = self.xml("META-INF/container.xml")
        opf = next(n.attrib["full-path"] for n in container.iter() if _tag(n) == "rootfile")
        package = self.xml(opf)
        if _tag(package) != "package":
            raise EpubError("Invalid EPUB package.")
        encrypted = set()
        if "META-INF/encryption.xml" in self.archive.NameToInfo:
            # Font obfuscation is common even in DRM-free books. Ignore unused fonts.
            encrypted = {_resolve("", n.get("URI", "")) for n in self.xml("META-INF/encryption.xml").iter()
                         if _tag(n) == "cipherreference"}
        meta = {}
        for key, tag in [("title", "title"), ("author", "creator")]:
            meta[key] = next((_text(n) for n in package.iter() if _tag(n) == tag and _text(n)), None)
        items = {n.attrib["id"]: n for n in package.findall("{*}manifest/{*}item")}
        labels = {}
        for entry in items.values():
            nav = "nav" in entry.get("properties", "").split()
            ncx = entry.get("media-type") == "application/x-dtbncx+xml"
            if not (nav or ncx):
                continue
            path = _resolve(opf, entry.get("href", ""))
            if path not in self.archive.NameToInfo:
                continue
            try:
                contents = self.xml(path)
            except ET.ParseError:
                continue
            if nav:
                # EPUB 3 also links individual pages and landmarks in this file.
                # Prefer the declared TOC, tolerating older untyped navigation.
                sections = [n for n in contents.iter() if _tag(n) == "nav"]
                untyped = None
                for section in sections:
                    kinds = section.get("{http://www.idpf.org/2007/ops}type", "").split()
                    roles = section.get("role", "").split()
                    if "toc" in kinds or "doc-toc" in roles:
                        contents = section
                        break
                    if not kinds and not roles and untyped is None:
                        untyped = section
                else:
                    if sections and untyped is None:
                        continue
                    if untyped is not None:
                        contents = untyped
            for node in contents.iter():
                if nav and _tag(node) == "a":
                    labels.setdefault(_resolve(path, node.get("href", "")), _text(node))
                elif ncx and _tag(node) == "navpoint":
                    target = node.find("{*}content")
                    label = node.find("{*}navLabel")
                    if target is not None and label is not None:
                        labels.setdefault(_resolve(path, target.get("src", "")), _text(label))

        chapters, pending = [], []
        spine = package.findall("{*}spine/{*}itemref")
        if len(spine) > 10_000:
            raise EpubError("This EPUB contains too many sections.")
        linear = [ref for ref in spine if ref.get("linear") != "no"]
        # Some publishers split every chapter into dozens of tiny XHTML files.
        # Only group when several TOC targets match a heavily fragmented spine.
        targets = {_resolve(opf, items[ref.attrib["idref"]].get("href", ""))
                   for ref in linear}.intersection(labels) - {""}
        fragmented = len(targets) >= 2 and len(linear) >= 3 * len(targets)
        grouping = False
        for position, ref in enumerate(spine, 1):
            if ref.get("linear") == "no":
                continue
            entry = items[ref.attrib["idref"]]
            if "nav" in entry.get("properties", "").split():
                continue
            path = _resolve(opf, entry.attrib["href"])
            if path in encrypted:
                raise EpubError("Encrypted chapters are unsupported. Choose a DRM-free EPUB.")
            if not path or path not in self.archive.NameToInfo:
                raise EpubError("This EPUB is missing a chapter.")
            chapter = self.chapter(path, position, labels.get(path))
            headed = chapter.pop("has_heading")
            if path in targets:
                grouping = False
            if not chapter["blocks"]:
                pending.extend(chapter["media"])
                continue
            chapter["media"] = pending + chapter["media"]
            pending = []
            if grouping and not headed:
                previous = chapters[-1]
                for image in chapter["media"]:
                    image["after_para_index"] += len(previous["blocks"])
                previous["media"].extend(chapter["media"])
                previous["blocks"].extend(chapter["blocks"])
                continue
            grouping = fragmented and (grouping or path in targets)
            chapter["number"] = len(chapters) + 1
            if not chapter["title"]:
                chapter["title"] = f"Section {chapter['number']}"
            chapters.append(chapter)
        if not chapters:
            raise EpubError("No readable text found. Choose a reflowable, DRM-free EPUB.")
        for image in pending:
            image["after_para_index"] = len(chapters[-1]["blocks"]) - 1
            chapters[-1]["media"].append(image)
        if fragmented:
            for chapter in chapters:
                reindex_blocks(chapter["blocks"])
                chapter["text_content"] = blocks_to_text(chapter["blocks"])
        return meta, chapters


def extract_epub(path, output):
    try:
        with ZipFile(path) as archive:
            return Publication(archive, output).parse()
    except EpubError:
        raise
    except (BadZipFile, KeyError, StopIteration, ValueError, RuntimeError, ET.ParseError, EOFError, zlib.error) as exc:
        raise EpubError("Cannot read this EPUB. Choose a valid DRM-free EPUB 2 or 3 book.") from exc
