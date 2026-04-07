import sys
import shutil
from pathlib import Path
from subprocess import run
from uuid import uuid4


def test_main_generates_html_report():
    repo_root = Path(__file__).resolve().parents[1]
    temp_dir = repo_root / ".pytest-artifacts" / f"cli-{uuid4().hex}"
    config_path = temp_dir / "smoke.yaml"
    output_path = temp_dir / "nested" / "report.html"
    try:
        temp_dir.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            "\n".join(
                [
                    "global_bandwidth_gbps: 400",
                    "per_ssu_bandwidth_gbps: 50",
                    "chunk_size_mb: 10",
                    "ssu_count: 8",
                    "request_classes:",
                    "  short: {size_mb: 80, ratio: 0.60}",
                    "  medium: {size_mb: 320, ratio: 0.35}",
                    "  long: {size_mb: 1280, ratio: 0.05}",
                    "arrival_modes: [uniform]",
                    "load_sweep: [0.5]",
                    "enabled_policies: [rr]",
                    "warmup_s: 0.01",
                    "measurement_s: 0.02",
                    "time_step_us: 100",
                    "random_seed: 7",
                    "repetitions_by_arrival:",
                    "  uniform: 1",
                    "policies:",
                    "  wrr:",
                    "    class_weights: {short: 10, medium: 4, long: 2}",
                    "  mlfq_base:",
                    "    level_count: 8",
                    "    service_quantum_ms: 1.6",
                    "    boost_interval_ms: 25.6",
                    "  mlfq_byte:",
                    "    level_budgets_mb: [10, 20, 40, 80, 160, 320, 640]",
                    "    boost_interval_ms: 25.6",
                ]
            ),
            encoding="utf-8",
        )
        completed = run(
            [
                sys.executable,
                "main.py",
                "--config",
                str(config_path),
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
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_main_generates_wrr_search_report():
    repo_root = Path(__file__).resolve().parents[1]
    temp_dir = repo_root / ".pytest-artifacts" / f"wrr-cli-{uuid4().hex}"
    coarse_config_path = temp_dir / "coarse.yaml"
    fine_config_path = temp_dir / "fine.yaml"
    output_path = temp_dir / "nested" / "wrr-report.html"
    config_lines = [
        "global_bandwidth_gbps: 400",
        "per_ssu_bandwidth_gbps: 50",
        "chunk_size_mb: 1",
        "ssu_count: 8",
        "request_classes:",
        "  short: {size_mb: 80, ratio: 0.60}",
        "  medium: {size_mb: 320, ratio: 0.35}",
        "  long: {size_mb: 1280, ratio: 0.05}",
        "arrival_modes: [uniform]",
        "load_sweep: [0.9]",
        "enabled_policies: [rr, strict_priority, wrr]",
        "warmup_s: 0.0",
        "measurement_s: 0.01",
        "time_step_us: 100",
        "random_seed: 7",
        "repetitions_by_arrival:",
        "  uniform: 1",
        "policies:",
        "  wrr:",
        "    class_weights: {short: 10, medium: 4, long: 2}",
        "  mlfq_base:",
        "    level_count: 8",
        "    service_quantum_ms: 1.6",
        "    boost_interval_ms: 25.6",
        "  mlfq_byte:",
        "    level_budgets_mb: [10, 20, 40, 80, 160, 320, 640]",
        "    boost_interval_ms: 25.6",
        "  mlfq_base_opt:",
        "    level_quanta_ms: [1.6, 3.2, 6.4, 12.8, 25.6, 25.6, 25.6]",
        "    boost_interval_ms: 51.2",
        "    aging_threshold_ms: 6.4",
        "    same_level_class_weights: {short: 4, medium: 2, long: 1}",
        "  mlfq_byte_opt:",
        "    level_budgets_mb: [8, 16, 32, 64, 128, 256, 512]",
        "    boost_interval_ms: 51.2",
        "    aging_threshold_ms: 8.0",
        "    same_level_class_weights: {short: 4, medium: 2, long: 1}",
    ]
    try:
        temp_dir.mkdir(parents=True, exist_ok=True)
        coarse_config_path.write_text("\n".join(config_lines), encoding="utf-8")
        fine_config_path.write_text("\n".join(config_lines), encoding="utf-8")

        completed = run(
            [
                sys.executable,
                "main.py",
                "--wrr-search",
                "--coarse-config",
                str(coarse_config_path),
                "--fine-config",
                str(fine_config_path),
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
        html = output_path.read_text(encoding="utf-8").lower()
        assert "wrr search overview" in html
        assert "final wrr comparison" in html
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
