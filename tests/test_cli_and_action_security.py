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
