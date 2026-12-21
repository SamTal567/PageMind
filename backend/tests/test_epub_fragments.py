import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from epub_parser import extract_epub


@pytest.mark.parametrize("nav", [False, True], ids=["ncx", "epub3"])
def test_toc_groups_continuation_files_in_spine_order(tmp_path, nav):
    path = tmp_path / "fragments.epub"
    manifest = "".join(f'<item id="f{i}" href="{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(6))
    spine = "".join(f'<itemref idref="f{i}"/>' for i in range(6))
    with ZipFile(path, "w") as book:
        book.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>')
        toc = ('<item id="toc" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
               if nav else '<item id="toc" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
        book.writestr("book.opf", f"""<package><manifest>
            {toc}{manifest}</manifest><spine toc="toc">{spine}</spine></package>""")
        if nav:
            book.writestr("nav.xhtml", """<html xmlns:epub="http://www.idpf.org/2007/ops"><body>
                <nav epub:type="page-list"><a href="1.xhtml">2</a></nav>
                <nav epub:type="landmarks"><a href="0.xhtml">Body</a><a href="4.xhtml">Index</a></nav>
                <nav epub:type="toc"><a href="0.xhtml">First</a><a href="3.xhtml">Second</a></nav>
                </body></html>""")
        book.writestr("toc.ncx", """<ncx><navMap>
            <navPoint><navLabel><text>First</text></navLabel><content src="0.xhtml"/></navPoint>
            <navPoint><navLabel><text>Second</text></navLabel><content src="3.xhtml"/></navPoint>
            </navMap></ncx>""")
        for i in range(6):
            book.writestr(f"{i}.xhtml", f"<html><body><p>Fragment {i}</p></body></html>")

    _, chapters = extract_epub(path, tmp_path)
    assert [c["title"] for c in chapters] == ["First", "Second"]
    for index, chapter in enumerate(chapters):
        expected = [f"Fragment {i}" for i in range(index * 3, index * 3 + 3)]
        assert [block["text"] for block in chapter["blocks"]] == expected
        assert [block["index"] for block in chapter["blocks"]] == [0, 1, 2]
        assert chapter["text_content"].split() == " ".join(expected).split()
