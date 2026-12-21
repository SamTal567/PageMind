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


def test_definition_and_wrapped_bullets_preserve_grouping():
    blocks = classify_page_lines(
        [
            line("Speed optimized", y=50, font="MinionPro-It"),
            line(
                "These prioritize quick responses and",
                y=63,
                x=90,
                break_before=True,
            ),
            line("rapid iteration.", y=76, x=90, break_before=True),
            line("• First recommendation wraps", y=105, x=81, break_before=True),
            line("onto its second line.", y=118, x=90, break_before=True),
            line("2. Second recommendation.", y=140, x=81, break_before=True),
            line(
                "Its supporting detail continues.",
                y=153,
                x=90,
                break_before=True,
            ),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks[0] == {
        "type": "definition",
        "label": "Speed optimized",
        "text": "These prioritize quick responses and rapid iteration.",
        "page": 1,
        "index": 0,
        "para_hash": compute_para_hash(
            "Speed optimized\nThese prioritize quick responses and rapid iteration."
        ),
    }
    assert blocks[1:] == [
        {
            "type": "list_item",
            "list_kind": "unordered",
            "marker": "•",
            "level": 0,
            "text": "First recommendation wraps onto its second line.",
            "page": 1,
            "index": 1,
            "para_hash": compute_para_hash(
                "First recommendation wraps onto its second line."
            ),
        },
        {
            "type": "list_item",
            "list_kind": "ordered",
            "marker": "2.",
            "level": 0,
            "text": "Second recommendation. Its supporting detail continues.",
            "page": 1,
            "index": 2,
            "para_hash": compute_para_hash(
                "Second recommendation. Its supporting detail continues."
            ),
        },
    ]
    assert blocks_to_text(blocks) == (
        "Speed optimized\nThese prioritize quick responses and rapid iteration.\n\n"
        "First recommendation wraps onto its second line.\n\n"
        "Second recommendation. Its supporting detail continues."
    )
    semantic_source = (
        "Speed optimized These prioritize quick responses and rapid iteration. "
        "First recommendation wraps onto its second line. "
        "Second recommendation. Its supporting detail continues."
    )
    assert semantic_source.split() == blocks_to_text(blocks).split()


def test_monospace_code_keeps_newlines_and_scene_break_order():
    blocks = classify_page_lines(
        [
            line("def greet(name):", y=50, x=90, font="Courier"),
            line(
                "    return f'Hi {name}'",
                y=63,
                x=90,
                font="Courier",
                break_before=True,
            ),
            line("Following prose.", y=105, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[90],
        body_margin_x=72,
    )
    assert [block["type"] for block in blocks] == [
        "code",
        "scene_break",
        "paragraph",
    ]
    assert blocks[0] == {
        "type": "code",
        "text": "def greet(name):\n    return f'Hi {name}'",
        "page": 1,
        "index": 0,
        "para_hash": compute_para_hash("def greet(name):\n    return f'Hi {name}'"),
    }
    assert blocks[1] == {
        "type": "scene_break",
        "text": "* * *",
        "page": 1,
        "index": 1,
        "para_hash": compute_para_hash("* * *"),
    }


def test_nested_list_levels_markers_hashes_and_source_order():
    blocks = classify_page_lines(
        [
            line("• Parent repeats", y=50, x=81),
            line("parent repeats.", y=63, x=90, break_before=True),
            line("a) Child repeats", y=80, x=105, break_before=True, page=2),
            line("child repeats.", y=93, x=114, break_before=True, page=2),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks == [
        {
            "type": "list_item",
            "list_kind": "unordered",
            "marker": "•",
            "level": 0,
            "text": "Parent repeats parent repeats.",
            "page": 1,
            "index": 0,
            "para_hash": compute_para_hash("Parent repeats parent repeats."),
        },
        {
            "type": "list_item",
            "list_kind": "ordered",
            "marker": "a)",
            "level": 1,
            "text": "Child repeats child repeats.",
            "page": 2,
            "index": 1,
            "para_hash": compute_para_hash("Child repeats child repeats."),
        },
    ]
    assert blocks_to_text(blocks).split() == (
        "Parent repeats parent repeats. Child repeats child repeats."
    ).split()


def test_indented_quote_suppresses_boundaries_only_for_proven_run():
    blocks = classify_page_lines(
        [
            line("Before quote.", y=30),
            line("A quoted thought continues", y=55, x=96, break_before=True),
            line("across a second line.", y=68, x=97, break_before=True),
            line("After quote.", y=95, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks == [
        {
            "type": "paragraph",
            "text": "Before quote.",
            "page": 1,
            "index": 0,
            "para_hash": compute_para_hash("Before quote."),
        },
        {
            "type": "quote",
            "text": "A quoted thought continues across a second line.",
            "page": 1,
            "index": 1,
            "para_hash": compute_para_hash(
                "A quoted thought continues across a second line."
            ),
        },
        {
            "type": "paragraph",
            "text": "After quote.",
            "page": 1,
            "index": 2,
            "para_hash": compute_para_hash("After quote."),
        },
    ]


def test_explicit_italic_quotation_run_is_preserved_as_a_quote():
    blocks = classify_page_lines(
        [
            line('“Quoted words continue', y=50, font="MinionPro-It"),
            line(
                'and close on the next line.”',
                y=63,
                font="MinionPro-It",
                break_before=True,
            ),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks == [
        {
            "type": "quote",
            "text": "“Quoted words continue and close on the next line.”",
            "page": 1,
            "index": 0,
            "para_hash": compute_para_hash(
                "“Quoted words continue and close on the next line.”"
            ),
        }
    ]


def test_semantic_near_misses_keep_real_paragraph_boundaries():
    cases = [
        [
            line("No marker starts this", y=50, x=81),
            line("indented paragraph.", y=63, x=90, break_before=True),
        ],
        [
            line("not code", y=50, x=90),
            line("still not code", y=63, x=90, break_before=True),
        ],
        [
            line("Emphasized term", y=50, font="MinionPro-It"),
            line("first description", y=63, x=90, break_before=True),
            line("inconsistent description", y=76, x=110, break_before=True),
        ],
        [
            line("A lone indented thought", y=50, x=96, break_before=True),
            line("returns to another indent", y=63, x=115, break_before=True),
        ],
        [
            line("Italic lead without a quote", y=50, font="MinionPro-It"),
            line(
                "italic continuation without closure",
                y=63,
                font="MinionPro-It",
                break_before=True,
            ),
        ],
        [line("only_monospaced()", y=50, x=90, font="Courier")],
        [
            line("same_font()", y=50, x=90, font="Courier"),
            line("different_shape()", y=63, x=120, font="Courier", break_before=True),
        ],
    ]
    for lines in cases:
        blocks = classify_page_lines(
            lines,
            body_size=10.5,
            heading_levels={},
            scene_break_ys=[],
            body_margin_x=72,
        )
        assert all(block["type"] == "paragraph" for block in blocks)
        assert len(blocks) == sum(
            item.paragraph_break_before for item in lines
        ) + (not lines[0].paragraph_break_before)


def test_unproven_dash_and_year_prefixes_remain_prose():
    for text in (
        "- This dash starts ordinary prose.",
        "2026. This year starts ordinary prose.",
    ):
        blocks = classify_page_lines(
            [line(text, y=50)],
            body_size=10.5,
            heading_levels={},
            scene_break_ys=[],
            body_margin_x=72,
        )
        assert [(block["type"], block["text"]) for block in blocks] == [
            ("paragraph", text)
        ]


def test_list_structure_is_excluded_from_identity_but_definition_label_is_not():
    blocks = reindex_blocks(
        [
            {
                "type": "list_item",
                "list_kind": "unordered",
                "marker": "•",
                "level": 0,
                "text": "Repeated visible words.",
                "page": 1,
            },
            {
                "type": "list_item",
                "list_kind": "ordered",
                "marker": "7.",
                "level": 1,
                "text": "Repeated visible words.",
                "page": 1,
            },
            {
                "type": "definition",
                "label": "Label",
                "text": "Repeated visible words.",
                "page": 1,
            },
        ]
    )
    assert blocks[0]["para_hash"] == blocks[1]["para_hash"] == semantic_hash(
        "Repeated visible words."
    )
    assert blocks[2]["para_hash"] == semantic_hash(
        "Repeated visible words.", "Label"
    )
    assert blocks[2]["para_hash"] != blocks[0]["para_hash"]
    assert blocks_to_text(blocks) == (
        "Repeated visible words.\n\nRepeated visible words.\n\n"
        "Label\nRepeated visible words."
    )


def test_dehyphenation_is_bounded_and_hashes_canonical_visible_text():
    blocks = classify_page_lines(
        [
            line("An inter-", y=30),
            line("national result.", y=43),
            line("A co­", y=60, break_before=True),
            line("operative result.", y=73),
            line("A well-known phrase", y=90, break_before=True),
            line("stays literal.", y=103),
            line("inter-", y=120, break_before=True),
            line("National boundary.", y=133),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert [block["text"] for block in blocks] == [
        "An international result.",
        "A cooperative result.",
        "A well-known phrase stays literal.",
        "inter- National boundary.",
    ]
    assert [block["para_hash"] for block in blocks] == [
        compute_para_hash(block["text"]) for block in blocks
    ]


def test_dehyphenation_never_rewrites_markers_code_or_crosses_a_boundary():
    blocks = classify_page_lines(
        [
            line("- inter-", y=30, x=81),
            line("national item.", y=43, x=90, break_before=True),
            line("- well-known item.", y=60, x=81, break_before=True),
            line("code_inter-", y=90, x=90, font="Courier", break_before=True),
            line("national", y=103, x=90, font="Courier", break_before=True),
            line("prose inter-", y=130, break_before=True),
            line("national boundary.", y=150, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[],
        body_margin_x=72,
    )
    assert blocks[0]["marker"] == "-"
    assert blocks[0]["text"] == "international item."
    assert blocks[1]["marker"] == "-"
    assert blocks[1]["text"] == "well-known item."
    assert blocks[2]["type"] == "code"
    assert blocks[2]["text"] == "code_inter-\nnational"
    assert blocks[3]["text"] == "prose inter-"
    assert blocks[4]["text"] == "national boundary."
    assert all(
        block["para_hash"]
        == compute_para_hash(
            f"{block['label']}\n{block['text']}" if block.get("label") else block["text"]
        )
        for block in blocks
    )


def test_scene_break_coordinates_are_bounded_deduplicated_and_ordered():
    blocks = classify_page_lines(
        [
            line("First.", y=20),
            line("Second.", y=50, break_before=True),
            line("Third.", y=80, break_before=True),
            line("Fourth.", y=110, break_before=True),
        ],
        body_size=10.5,
        heading_levels={},
        scene_break_ys=[140, 65, 35, 10, 36, 65, 95],
        body_margin_x=72,
    )
    assert blocks == [
        {
            "type": "paragraph",
            "text": "First.",
            "page": 1,
            "index": 0,
            "para_hash": compute_para_hash("First."),
        },
        {
            "type": "scene_break",
            "text": "* * *",
            "page": 1,
            "index": 1,
            "para_hash": compute_para_hash("* * *"),
        },
        {
            "type": "paragraph",
            "text": "Second.",
            "page": 1,
            "index": 2,
            "para_hash": compute_para_hash("Second."),
        },
        {
            "type": "scene_break",
            "text": "* * *",
            "page": 1,
            "index": 3,
            "para_hash": compute_para_hash("* * *"),
        },
        {
            "type": "paragraph",
            "text": "Third.",
            "page": 1,
            "index": 4,
            "para_hash": compute_para_hash("Third."),
        },
        {
            "type": "scene_break",
            "text": "* * *",
            "page": 1,
            "index": 5,
            "para_hash": compute_para_hash("* * *"),
        },
        {
            "type": "paragraph",
            "text": "Fourth.",
            "page": 1,
            "index": 6,
            "para_hash": compute_para_hash("Fourth."),
        },
    ]


def test_body_margin_fallback_ignores_large_heading_x_coordinate():
    blocks = classify_page_lines(
        [
            line("Heading", y=20, x=20, size=18.9),
            line("• Body item", y=50, x=81),
            line("wraps here.", y=63, x=90, break_before=True),
        ],
        body_size=10.5,
        heading_levels={"heading": 1},
        scene_break_ys=[],
    )
    assert blocks[1]["type"] == "list_item"
    assert blocks[1]["level"] == 0


def test_glyph_and_parenthesized_markers_need_no_renumbering():
    blocks = classify_page_lines(
        [line("●First item", y=65), line("(c) Next item", y=90),
         line("Body follows.", y=148, x=90, break_before=True)],
        body_size=10.5, heading_levels={}, scene_break_ys=[],
    )
    assert [(b["type"], b.get("marker")) for b in blocks] == [
        ("list_item", "●"), ("list_item", "(c)"), ("paragraph", None)
    ]
