import argparse
from datetime import datetime
from pathlib import Path

from report.html_renderer import render_report
from simulator.config import load_config
from simulator.engine import run_experiment_matrix


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    parser.add_argument("--output", type=Path, default=Path("outputs/report.html"))
    args = parser.parse_args()

    config = load_config(args.config)
    results = run_experiment_matrix(config)
    html = render_report(
        results,
        config=config,
        generated_at=datetime.now().astimezone().isoformat(timespec="seconds"),
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"HTML report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
