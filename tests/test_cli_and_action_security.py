import subprocess
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).parents[1]


def test_cli_returns_nonzero_for_invalid_action():
    result = subprocess.run(
        [sys.executable, "maps_workflow/main.py", "--action", "invalid"],
        cwd=REPOSITORY_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "Invalid action" in result.stdout


def test_composite_action_does_not_interpolate_untrusted_inputs_in_shell():
    action = (REPOSITORY_ROOT / "action.yaml").read_text(encoding="utf-8")

    get_result_step = action.split("    - name: Get the result", maxsplit=1)[1]
    run_script = get_result_step.split("      run: |", maxsplit=1)[1]
    assert "${{ inputs.maps }}" not in run_script
    assert "${{ inputs.action }}" not in run_script
    assert 'exit "$overall_status"' in run_script


def test_cli_rejects_oversized_map_before_parsing(tmp_path):
    big = tmp_path / "big.map"
    big.write_bytes(b"\0" * (10 * 1024**2 + 1))

    result = subprocess.run(
        [sys.executable, "maps_workflow/main.py", "--ci", "--action", "check", "--map", str(big)],
        cwd=REPOSITORY_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "Check max allowed file size" in result.stdout
    assert "Check if map has" not in result.stdout


def test_composite_action_limits_the_container_and_uses_a_random_output_delimiter():
    action = (REPOSITORY_ROOT / "action.yaml").read_text(encoding="utf-8")

    flags = (
        "--memory 1g",
        "--memory-swap 1g",
        "--pids-limit",
        "--cpus",
        "timeout --signal=TERM --kill-after=10 300",
    )
    for flag in flags:
        assert flag in action
    assert "status<<EOF" not in action
    assert 'echo "status<<$delimiter"' in action
    assert "openssl rand -hex" in action
