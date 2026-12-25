import subprocess
import sys
from pathlib import Path

import pytest
import twmap

from maps_workflow.rules import image, setting

REPOSITORY_ROOT = Path(__file__).parents[1]
MAP = REPOSITORY_ROOT / "tests" / "maps" / "Aip-Gores.map"
QUESTS = ["Q_NO_HAMMER", "Q_NO_PLATFORM", "Q_TEAM_15"]


def quest_rule(map_file):
    params = {"field": "sv_kog_map_quests", "type": "list", "values": QUESTS}
    return setting.Valid("map", map_file, params)


def map_with_settings(settings):
    map_file = twmap.Map(str(MAP))
    map_file.info.settings = settings
    return map_file


def test_quest_setting_accepts_allowed_values():
    assert quest_rule(map_with_settings(["sv_kog_map_quests Q_NO_HAMMER,Q_TEAM_15"])).evaluate() == []


def test_quest_setting_rejects_unknown_value():
    violations = quest_rule(map_with_settings(["sv_kog_map_quests Q_NO_HAMMER,Q_EVIL"])).evaluate()

    assert [str(violation) for violation in violations] == [
        "\"Q_EVIL\" in \"sv_kog_map_quests\" is not in ['Q_NO_HAMMER', 'Q_NO_PLATFORM', 'Q_TEAM_15']"
    ]


def test_quest_setting_checks_every_line():
    violations = quest_rule(map_with_settings(["sv_kog_map_quests Q_NO_HAMMER", "sv_kog_map_quests nope"])).evaluate()

    assert len(violations) == 1


def test_missing_setting_is_not_a_violation():
    assert quest_rule(map_with_settings(["sv_other 1"])).evaluate() == []


def test_regex_setting_reports_mismatch_only():
    params = {"field": "sv_name", "type": "regex", "regex": r"^[a-z]+$"}
    rule = setting.Valid("map", map_with_settings(["sv_name abc", "sv_name ABC"]), params)

    assert len(rule.evaluate()) == 1


def test_image_rule_without_data_directories_does_not_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(image, "MAPRES_DIR", tmp_path / "missing")
    monkeypatch.setattr(image, "CUSTOM_MAPRES_DIR", tmp_path / "missing_custom")

    violations = image.Valid("map", twmap.Map(str(MAP)), {}).evaluate()

    assert len(violations) == 1
    assert "not available" in str(violations[0])


def test_image_rule_accepts_listed_external_mapres(tmp_path, monkeypatch):
    mapres = tmp_path / "mapres"
    mapres.mkdir()
    custom = tmp_path / "custom"
    custom.mkdir()
    map_file = twmap.Map(str(MAP))
    for img in map_file.images:
        if img.is_external():
            (mapres / f"{img.name}.png").write_bytes(b"")
    monkeypatch.setattr(image, "MAPRES_DIR", mapres)
    monkeypatch.setattr(image, "CUSTOM_MAPRES_DIR", custom)

    messages = [str(violation) for violation in image.Valid("map", map_file, {}).evaluate()]

    assert not any("not a valid mapres" in message for message in messages)


@pytest.mark.parametrize(
    ("settings", "returncode"),
    [(["sv_kog_map_quests Q_NO_HAMMER"], 0), (["sv_kog_map_quests Q_EVIL"], 1)],
)
def test_cli_check_gates_on_quest_setting(tmp_path, settings, returncode):
    map_path = tmp_path / "case.map"
    map_with_settings(settings).save(str(map_path))

    result = subprocess.run(
        [sys.executable, "maps_workflow/main.py", "--ci", "--action", "check", "--map", str(map_path)],
        cwd=REPOSITORY_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == returncode, result.stdout + result.stderr
    assert ("Q_EVIL" in result.stdout) == (returncode == 1)
