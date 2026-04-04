from dataclasses import dataclass
from pathlib import Path

import yaml


DEFAULT_ARRIVAL_MODES = ["poisson", "uniform"]
DEFAULT_LOAD_SWEEP = [0.5, 0.8, 1.0, 1.2]
DEFAULT_ENABLED_POLICIES = [
    "rr",
    "strict_priority",
    "wrr",
    "mlfq_base",
    "mlfq_byte",
]
DEFAULT_WARMUP_S = 0.5
DEFAULT_MEASUREMENT_S = 2.0
DEFAULT_RANDOM_SEED = 7


@dataclass(slots=True)
class RequestClassConfig:
    size_mb: int
    ratio: float


@dataclass(slots=True)
class WrrPolicyConfig:
    class_weights: dict[str, int]


@dataclass(slots=True)
class SimulationConfig:
    global_bandwidth_gbps: float
    per_ssu_bandwidth_gbps: float
    request_classes: dict[str, RequestClassConfig]
    policies: dict[str, object]
    arrival_modes: list[str]
    load_sweep: list[float]
    enabled_policies: list[str]
    warmup_s: float
    measurement_s: float
    random_seed: int


def load_config(path: Path) -> SimulationConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    request_classes = {
        name: RequestClassConfig(**payload)
        for name, payload in raw["request_classes"].items()
    }
    policies_raw = raw.get("policies", {})
    policies = {}
    if "wrr" in policies_raw:
        policies["wrr"] = WrrPolicyConfig(
            class_weights=policies_raw["wrr"]["class_weights"]
        )

    return SimulationConfig(
        global_bandwidth_gbps=float(raw["global_bandwidth_gbps"]),
        per_ssu_bandwidth_gbps=float(raw["per_ssu_bandwidth_gbps"]),
        request_classes=request_classes,
        policies=policies,
        arrival_modes=list(raw.get("arrival_modes", DEFAULT_ARRIVAL_MODES)),
        load_sweep=[float(value) for value in raw.get("load_sweep", DEFAULT_LOAD_SWEEP)],
        enabled_policies=list(
            raw.get("enabled_policies", DEFAULT_ENABLED_POLICIES)
        ),
        warmup_s=float(raw.get("warmup_s", DEFAULT_WARMUP_S)),
        measurement_s=float(raw.get("measurement_s", DEFAULT_MEASUREMENT_S)),
        random_seed=int(raw.get("random_seed", DEFAULT_RANDOM_SEED)),
    )
