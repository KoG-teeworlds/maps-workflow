from pathlib import Path

from maps_workflow.votes_files_check import check_ascii_files, find_invalid_characters


def test_checker_accepts_documented_vote_symbols(tmp_path: Path):
    (tmp_path / "votes.cfg").write_text('add_vote "★☆ ☒☐" "info"\n', encoding="utf-8")

    assert find_invalid_characters(tmp_path) == []
    assert check_ascii_files(tmp_path)


def test_checker_reports_location_and_fails_for_unknown_unicode(tmp_path: Path):
    (tmp_path / "votes.cfg").write_text('add_vote "safe" "info"\n💣\n', encoding="utf-8")

    violations = find_invalid_characters(tmp_path)

    assert len(violations) == 1
    assert "votes.cfg:2:1" in violations[0]
    assert "U+1F4A3" in violations[0]
    assert not check_ascii_files(tmp_path)
