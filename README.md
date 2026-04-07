# PrefixCache Eval

PrefixCache KVCache scheduling simulator for evaluating request completion time under different priority scheduling policies.

## What This Repo Contains

- A packet-level simulator for PrefixCache KVCache fetch traffic.
- Policy implementations for `RR`, `Strict Priority`, `WRR`, `MLFQ_base`, `MLFQ_byte`, and optimized MLFQ variants.
- HTML report generation with per-scenario summaries and completion-time CDF plots.
- WRR weight search support for comparing `RR / SP / WRR_default / WRR_best`.

## Project Layout

- `main.py`: CLI entry point for running simulations and WRR search.
- `configs/`: default and study-specific experiment configurations.
- `simulator/`: workload generation, placement, allocation, engine, metrics, and WRR search logic.
- `policies/`: scheduling policy implementations.
- `report/`: HTML rendering and Plotly chart generation.
- `tests/`: simulator, policy, CLI, and report test coverage.
- `outputs/`: selected generated HTML reports.

## Environment

- Python `>=3.12`
- Dependencies:
  - `PyYAML>=6.0`
  - `plotly>=6.0`

Install dependencies with:

```bash
python -m pip install PyYAML plotly pytest
```

## Quick Start

Run the default experiment matrix:

```bash
python main.py --config configs/default.yaml --output outputs/report.html
```

Run the WRR weight search study:

```bash
python main.py --wrr-search --output outputs/wrr-search-report.html
```

## Default System Model

- Global bandwidth: `400 Gbps`
- Per-SSU bandwidth: `50 Gbps`
- Default chunk size: `10 MB`
- SSU count: `32`
- Request classes:
  - `short`: `80 MB`, ratio `0.60`
  - `medium`: `320 MB`, ratio `0.35`
  - `long`: `1280 MB`, ratio `0.05`

## Selected HTML Reports

- [WRR weight search report](outputs/wrr-search-report.html)
- [Optimized MLFQ study report](outputs/mlfq-opt-study-report.html)
- [KVBlock 1 MB shared-trace 5 s residual-fixed report](outputs/kvblock-1mb-load-0.9-1.0-shared-trace-5s-residual-fixed-report.html)
