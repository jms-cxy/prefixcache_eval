import sys
from pathlib import Path
from subprocess import run
from uuid import uuid4


def test_main_generates_html_report():
    repo_root = Path(__file__).resolve().parents[1]
    output_path = repo_root / ".pytest-tmp" / f"cli-{uuid4().hex}" / "nested" / "report.html"
    completed = run(
        [
            sys.executable,
            "main.py",
            "--config",
            "configs/default.yaml",
            "--output",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=repo_root,
    )

    assert completed.returncode == 0, completed.stderr
    assert output_path.exists()
    assert "<!DOCTYPE html>" in output_path.read_text(encoding="utf-8")
    assert f"HTML report written to {output_path}" in completed.stdout
