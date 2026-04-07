import argparse
from datetime import datetime
from pathlib import Path

from report.html_renderer import render_report
from simulator.config import load_config
from simulator.engine import run_experiment_matrix
from simulator.wrr_search import run_wrr_weight_search


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    parser.add_argument("--wrr-search", action="store_true")
    parser.add_argument(
        "--coarse-config",
        type=Path,
        default=Path("configs/wrr-search-coarse.yaml"),
    )
    parser.add_argument(
        "--fine-config",
        type=Path,
        default=Path("configs/wrr-search-fine.yaml"),
    )
    parser.add_argument("--output", type=Path, default=Path("outputs/report.html"))
    args = parser.parse_args()

    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    if args.wrr_search:
        coarse_config = load_config(args.coarse_config)
        fine_config = load_config(args.fine_config)
        search_result = run_wrr_weight_search(
            coarse_config=coarse_config,
            fine_config=fine_config,
        )
        html = render_report(
            search_result["final_results"],
            config=fine_config,
            generated_at=generated_at,
            report_metadata=search_result["report_metadata"],
        )
    else:
        config = load_config(args.config)
        results = run_experiment_matrix(config)
        html = render_report(
            results,
            config=config,
            generated_at=generated_at,
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"HTML report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
