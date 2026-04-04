from dataclasses import dataclass
from pathlib import Path

import yaml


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


def load_config(path: Path) -> SimulationConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    request_classes = {
        name: RequestClassConfig(**payload)
        for name, payload in raw["request_classes"].items()
    }
    policies = {
        "wrr": WrrPolicyConfig(class_weights=raw["policies"]["wrr"]["class_weights"])
    }
    return SimulationConfig(
        global_bandwidth_gbps=raw["global_bandwidth_gbps"],
        per_ssu_bandwidth_gbps=raw["per_ssu_bandwidth_gbps"],
        request_classes=request_classes,
        policies=policies,
    )