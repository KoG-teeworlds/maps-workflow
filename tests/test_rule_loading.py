import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from maps_workflow.rules import image

REPOSITORY_ROOT = Path(__file__).parents[1]
TINY_MAP = REPOSITORY_ROOT / "tests" / "maps" / "tiny_finishable_map.map"


@pytest.fixture
def main_module(monkeypatch):
    package = REPOSITORY_ROOT / "maps_workflow"
    monkeypatch.syspath_prepend(str(package))
    spec = importlib.util.spec_from_file_location("maps_workflow_main", package / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rule_config(rule_type):
    return {
        "name": "Broken",
        "module": "rules.image",
        "class_name": "Valid",
        "description": "d",
        "type": rule_type,
        "depends_on": [],
        "params": None,
    }


def external_image(name):
    return SimpleNamespace(
        name=name,
        height=lambda: 16,
        width=lambda: 16,
        is_embedded=lambda: False,
        is_external=lambda: True,
    )


def test_importing_the_image_rule_needs_no_data_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    importlib.reload(image)


def test_missing_mapres_directories_are_a_violation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rule = image.Valid("map.map", SimpleNamespace(images=[]), None)

    violations = rule.evaluate()

    assert len(violations) == 1
    assert "not available" in str(violations[0])


def test_mapres_lists_are_read_when_present(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data" / "mapres").mkdir(parents=True)
    (tmp_path / "data" / "custom_mapres").mkdir()
    (tmp_path / "data" / "mapres" / "grass_main.png").write_bytes(b"")
    map_file = SimpleNamespace(images=[external_image("grass_main"), external_image("unknown")])

    violations = image.Valid("map.map", map_file, None).evaluate()

    assert [str(v) for v in violations] == [
        "unknown is not a valid mapres, either the mapres is missing or you have used a wrong one"
    ]


@pytest.mark.parametrize(
    ("rule_type", "status_name", "blocks"),
    [("skip", "SKIP", False), ("fail", "WARN", False), ("require", "FAILED", True)],
)
def test_broken_rule_module_honors_the_rule_type(main_module, monkeypatch, rule_type, status_name, blocks):
    def explode(name):
        raise OSError("module failed")

    monkeypatch.setattr(main_module.importlib, "import_module", explode)
    statuses = {}

    result = main_module._process_single_rule(rule_config(rule_type), statuses, "map.map", None)

    assert statuses["Broken"].status is main_module.Status[status_name]
    assert (result is not None) is blocks


def test_unknown_rule_class_honors_the_rule_type(main_module):
    config = rule_config("require") | {"class_name": "Missing"}

    result = main_module._process_single_rule(config, {}, "map.map", None)

    assert result[0] is False


def test_check_runs_without_the_mapres_data():
    result = subprocess.run(
        [sys.executable, "maps_workflow/main.py", "--action", "check", "--ci", "--map", str(TINY_MAP)],
        cwd=REPOSITORY_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "Workflow failed due to required rule failure" in output
    assert "could not be loaded" not in output
    assert "ModuleNotFoundError" not in output
    assert "FileNotFoundError" not in output
