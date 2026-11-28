from pathlib import Path

import polars as pl
import pytest

from maps_workflow.vote_menu_generator import (
    format_vote_line,
    generate_vote_file,
    get_stars,
    quote_cfg,
    truncate_display_name,
)


def test_truncate_display_name_obeys_limit_without_negative_slicing():
    assert truncate_display_name("Map", "Mapper", limit=31) == "Mapper"
    assert truncate_display_name("M" * 30, "Mapper", limit=31) == ""
    result = truncate_display_name("Long Map", "Long Mapper Name", limit=16)
    assert f"Long Map by {result}" == "Long Map by Long"


def test_stars_are_bounded_in_both_directions():
    assert get_stars("+9", 3) == "★★★"
    assert get_stars("-2", 3) == "☆☆☆"
    assert get_stars("invalid", 3) == "☆☆☆"


def test_cfg_quoting_escapes_quotes_and_backslashes():
    assert quote_cfg('Map "A" \\') == '"Map \\"A\\" \\\\"'
    assert format_vote_line("Safe display", 'Map "A"') == (
        'add_vote "Safe display" "change_map \\"Map \\\\\\"A\\\\\\"\\""'
    )


@pytest.mark.parametrize("payload", ("Map;quit", "Map\nquit", "Map\rquit", "Map\x00quit"))
def test_vote_line_rejects_command_separators_and_controls(payload: str):
    with pytest.raises(ValueError, match="forbidden"):
        format_vote_line("Safe display", payload)


def test_generate_vote_file_rejects_untrusted_catalog_fields(tmp_path: Path):
    data = pl.DataFrame(
        {
            "difficulty": ["SOL"],
            "map_name": ["SafeMap"],
            "mappers": ["Mapper;quit"],
            "stars": ["3"],
            "points": [100],
            "length": ["S"],
        }
    )

    with pytest.raises(ValueError, match="mappers"):
        generate_vote_file(data, "SOL", tmp_path)
    assert not list(tmp_path.iterdir())


def test_generate_vote_file_writes_safe_nested_command(tmp_path: Path):
    data = pl.DataFrame(
        {
            "difficulty": ["SOL"],
            "map_name": ['Map "One"'],
            "mappers": ["Mapper"],
            "stars": ["3"],
            "points": [100],
            "length": ["S"],
        }
    )

    output = generate_vote_file(data, "SOL", tmp_path)

    assert output is not None
    text = output.read_text(encoding="utf-8")
    assert "change_map" in text
    assert 'Map \\\\\\"One\\\\\\"' in text
    assert text.endswith("\n")
