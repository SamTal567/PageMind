import sys
from pathlib import Path

backend_dir = str(Path(__file__).resolve().parents[1])
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from parser import compute_para_hash
from structured_content import (
    LayoutLine,
    blocks_to_text,
    classify_page_lines,
    reindex_blocks,
    semantic_hash,
)


def line(
    text,
    *,
    y,
    x=72,
    size=10.5,
    font="MinionPro-Regular",
    flags=0,
    page=1,
    break_before=False,
):
    return LayoutLine(
        page=page,
        y=y,
        x=x,
        width=max(20.0, len(text) * size * 0.45),
        text=text,
        size=size,
        font=font,
        flags=flags,
        paragraph_break_before=break_before,
    )


def test_bookmark_headings_clamp_to_reader_levels():
    blocks = classify_page_lines(
        [
            line("AI Models", y=50, size=18.9, font="MyriadPro-SemiboldCond"),
            line("Body text continues here.", y=80),
            line("Model Categories", y=120, size=15.8, font="MyriadPro-SemiboldCond"),
            line("More body text.", y=150),
        ],
        body_size=10.5,
        heading_levels={"ai models": 1, "model categories": 4},
        scene_break_ys=[],
    )
    assert [(block["type"], block.get("level")) for block in blocks] == [
        ("heading", 2),
        ("paragraph", None),
        ("heading", 3),
        ("paragraph", None),
    ]
    assert blocks_to_text(blocks) == (
        "AI Models\n\nBody text continues here.\n\nModel Categories\n\nMore body text."
    )


def test_real_font_heading_requires_observed_surrounding_space():
    blocks = classify_page_lines(
        [
            line("Earlier prose.", y=30),
            line(
                "Unbookmarked Subheading",
                y=70,
                size=15.8,
                font="MyriadPro-SemiboldCond",
            ),
            line("Later prose.", y=105),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [block["type"] for block in blocks] == [
        "paragraph",
        "heading",
        "paragraph",
    ]


def test_page_edge_large_short_line_falls_back_without_fabricated_gap():
    blocks = classify_page_lines(
        [line("Possibly important", y=50, size=15.8), line("ordinary continuation", y=63)],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [block["type"] for block in blocks] == ["paragraph"]
    assert blocks[0]["text"] == "Possibly important ordinary continuation"


def test_wrapped_lines_join_but_precomputed_paragraph_boundary_does_not():
    blocks = classify_page_lines(
        [
            line("First paragraph wraps", y=50),
            line("without losing words.", y=63),
            line("Second paragraph starts.", y=90, x=90, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
    )
    assert [(block["type"], block["text"]) for block in blocks] == [
        ("paragraph", "First paragraph wraps without losing words."),
        ("paragraph", "Second paragraph starts."),
    ]
    assert blocks_to_text(blocks) == (
        "First paragraph wraps without losing words.\n\nSecond paragraph starts."
    )


def test_hash_parity_scene_break_and_one_based_page_contract():
    assert semantic_hash("  Visible   words  ") == compute_para_hash("Visible words")
    assert semantic_hash("Explanation", "Term") == compute_para_hash(
        "Term\nExplanation"
    )
    blocks = reindex_blocks([{"type": "scene_break", "text": "* * *", "page": 7}])
    assert blocks_to_text(blocks) == "* * *"
    assert blocks[0]["page"] == 7
    assert blocks[0]["para_hash"] == compute_para_hash("* * *")


def test_mixed_page_is_lossless_and_preserves_repeated_words_in_source_order():
    lines = [
        line("Repeat Patterns", y=50, size=18.9, font="MyriadPro-SemiboldCond"),
        line("word repeats word", y=80),
        line("without loss.", y=93),
        line("New paragraph starts.", y=120, x=90, break_before=True),
        line("Maybe title", y=145, size=15.8),
    ]

    blocks = classify_page_lines(
        lines,
        body_size=10.5,
        heading_levels={"repeat patterns": 1},
        scene_break_ys=[],
    )

    without_hashes = [
        {key: value for key, value in block.items() if key != "para_hash"}
        for block in blocks
    ]
    assert without_hashes == [
        {
            "type": "heading",
            "text": "Repeat Patterns",
            "level": 2,
            "page": 1,
            "index": 0,
        },
        {
            "type": "paragraph",
            "text": "word repeats word without loss.",
            "page": 1,
            "index": 1,
        },
        {
            "type": "paragraph",
            "text": "New paragraph starts. Maybe title",
            "page": 1,
            "index": 2,
        },
    ]
    rendered = blocks_to_text(blocks)
    assert rendered == (
        "Repeat Patterns\n\nword repeats word without loss.\n\n"
        "New paragraph starts. Maybe title"
    )
    source_tokens = " ".join(" ".join(item.text for item in lines).split())
    assert source_tokens == " ".join(rendered.split())
