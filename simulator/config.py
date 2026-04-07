from dataclasses import dataclass
from pathlib import Path

import yaml


DEFAULT_CHUNK_SIZE_MB = 10
DEFAULT_SSU_COUNT = 32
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
DEFAULT_MEASUREMENT_S = 5.0
DEFAULT_TIME_STEP_US = 10
DEFAULT_RANDOM_SEED = 7
DEFAULT_REPETITIONS_BY_ARRIVAL = {"poisson": 5, "uniform": 1}
DEFAULT_WRR_WEIGHTS = {"short": 10, "medium": 4, "long": 2}
DEFAULT_MLFQ_LEVEL_COUNT = 8
DEFAULT_MLFQ_SERVICE_QUANTUM_MS = 1.6
DEFAULT_MLFQ_BOOST_INTERVAL_MS = 25.6
DEFAULT_MLFQ_BYTE_BUDGETS_MB = [10, 20, 40, 80, 160, 320, 640]
DEFAULT_MLFQ_OPT_CLASS_WEIGHTS = {"short": 4, "medium": 2, "long": 1}
DEFAULT_MLFQ_BASE_OPT_LEVEL_QUANTA_MS = [1.6, 3.2, 6.4, 12.8, 25.6, 25.6, 25.6]
DEFAULT_MLFQ_BASE_OPT_AGING_THRESHOLD_MS = 6.4
DEFAULT_MLFQ_BASE_OPT_BOOST_INTERVAL_MS = 51.2
DEFAULT_MLFQ_BYTE_OPT_LEVEL_BUDGETS_MB = [8, 16, 32, 64, 128, 256, 512]
DEFAULT_MLFQ_BYTE_OPT_AGING_THRESHOLD_MS = 8.0
DEFAULT_MLFQ_BYTE_OPT_BOOST_INTERVAL_MS = 51.2


@dataclass(slots=True)
class RequestClassConfig:
    size_mb: int
    ratio: float


@dataclass(slots=True)
class WrrPolicyConfig:
    class_weights: dict[str, int]


@dataclass(slots=True)
class MlfqBasePolicyConfig:
    level_count: int
    service_quantum_ms: float
    boost_interval_ms: float


@dataclass(slots=True)
class MlfqBytePolicyConfig:
    level_budgets_mb: list[int]
    boost_interval_ms: float


@dataclass(slots=True)
class MlfqBaseOptPolicyConfig:
    level_quanta_ms: list[float]
    boost_interval_ms: float
    aging_threshold_ms: float
    same_level_class_weights: dict[str, int]


@dataclass(slots=True)
class MlfqByteOptPolicyConfig:
    level_budgets_mb: list[int]
    boost_interval_ms: float
    aging_threshold_ms: float
    same_level_class_weights: dict[str, int]


@dataclass(slots=True)
class SimulationConfig:
    global_bandwidth_gbps: float
    per_ssu_bandwidth_gbps: float
    chunk_size_mb: int
    ssu_count: int
    request_classes: dict[str, RequestClassConfig]
    policies: dict[str, object]
    arrival_modes: list[str]
    load_sweep: list[float]
    enabled_policies: list[str]
    warmup_s: float
    measurement_s: float
    time_step_us: float
    random_seed: int
    repetitions_by_arrival: dict[str, int]


def load_config(path: Path) -> SimulationConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    request_classes = {
        name: RequestClassConfig(**payload)
        for name, payload in raw["request_classes"].items()
    }
    policies_raw = raw.get("policies", {})
    policies = {
        "wrr": WrrPolicyConfig(
            class_weights=dict(
                policies_raw.get("wrr", {}).get("class_weights", DEFAULT_WRR_WEIGHTS)
            )
        ),
        "mlfq_base": MlfqBasePolicyConfig(
            level_count=int(
                policies_raw.get("mlfq_base", {}).get(
                    "level_count",
                    DEFAULT_MLFQ_LEVEL_COUNT,
                )
            ),
            service_quantum_ms=float(
                policies_raw.get("mlfq_base", {}).get(
                    "service_quantum_ms",
                    DEFAULT_MLFQ_SERVICE_QUANTUM_MS,
                )
            ),
            boost_interval_ms=float(
                policies_raw.get("mlfq_base", {}).get(
                    "boost_interval_ms",
                    DEFAULT_MLFQ_BOOST_INTERVAL_MS,
                )
            ),
        ),
        "mlfq_byte": MlfqBytePolicyConfig(
            level_budgets_mb=[
                int(value)
                for value in policies_raw.get("mlfq_byte", {}).get(
                    "level_budgets_mb",
                    DEFAULT_MLFQ_BYTE_BUDGETS_MB,
                )
            ],
            boost_interval_ms=float(
                policies_raw.get("mlfq_byte", {}).get(
                    "boost_interval_ms",
                    DEFAULT_MLFQ_BOOST_INTERVAL_MS,
                )
            ),
        ),
        "mlfq_base_opt": MlfqBaseOptPolicyConfig(
            level_quanta_ms=[
                float(value)
                for value in policies_raw.get("mlfq_base_opt", {}).get(
                    "level_quanta_ms",
                    DEFAULT_MLFQ_BASE_OPT_LEVEL_QUANTA_MS,
                )
            ],
            boost_interval_ms=float(
                policies_raw.get("mlfq_base_opt", {}).get(
                    "boost_interval_ms",
                    DEFAULT_MLFQ_BASE_OPT_BOOST_INTERVAL_MS,
                )
            ),
            aging_threshold_ms=float(
                policies_raw.get("mlfq_base_opt", {}).get(
                    "aging_threshold_ms",
                    DEFAULT_MLFQ_BASE_OPT_AGING_THRESHOLD_MS,
                )
            ),
            same_level_class_weights=dict(
                policies_raw.get("mlfq_base_opt", {}).get(
                    "same_level_class_weights",
                    DEFAULT_MLFQ_OPT_CLASS_WEIGHTS,
                )
            ),
        ),
        "mlfq_byte_opt": MlfqByteOptPolicyConfig(
            level_budgets_mb=[
                int(value)
                for value in policies_raw.get("mlfq_byte_opt", {}).get(
                    "level_budgets_mb",
                    DEFAULT_MLFQ_BYTE_OPT_LEVEL_BUDGETS_MB,
                )
            ],
            boost_interval_ms=float(
                policies_raw.get("mlfq_byte_opt", {}).get(
                    "boost_interval_ms",
                    DEFAULT_MLFQ_BYTE_OPT_BOOST_INTERVAL_MS,
                )
            ),
            aging_threshold_ms=float(
                policies_raw.get("mlfq_byte_opt", {}).get(
                    "aging_threshold_ms",
                    DEFAULT_MLFQ_BYTE_OPT_AGING_THRESHOLD_MS,
                )
            ),
            same_level_class_weights=dict(
                policies_raw.get("mlfq_byte_opt", {}).get(
                    "same_level_class_weights",
                    DEFAULT_MLFQ_OPT_CLASS_WEIGHTS,
                )
            ),
        ),
    }

    repetitions_raw = raw.get("repetitions_by_arrival", DEFAULT_REPETITIONS_BY_ARRIVAL)
    repetitions_by_arrival = {
        str(mode): int(count) for mode, count in repetitions_raw.items()
    }

    return SimulationConfig(
        global_bandwidth_gbps=float(raw["global_bandwidth_gbps"]),
        per_ssu_bandwidth_gbps=float(raw["per_ssu_bandwidth_gbps"]),
        chunk_size_mb=int(raw.get("chunk_size_mb", DEFAULT_CHUNK_SIZE_MB)),
        ssu_count=int(raw.get("ssu_count", DEFAULT_SSU_COUNT)),
        request_classes=request_classes,
        policies=policies,
        arrival_modes=list(raw.get("arrival_modes", DEFAULT_ARRIVAL_MODES)),
        load_sweep=[float(value) for value in raw.get("load_sweep", DEFAULT_LOAD_SWEEP)],
        enabled_policies=list(raw.get("enabled_policies", DEFAULT_ENABLED_POLICIES)),
        warmup_s=float(raw.get("warmup_s", DEFAULT_WARMUP_S)),
        measurement_s=float(raw.get("measurement_s", DEFAULT_MEASUREMENT_S)),
        time_step_us=float(raw.get("time_step_us", DEFAULT_TIME_STEP_US)),
        random_seed=int(raw.get("random_seed", DEFAULT_RANDOM_SEED)),
        repetitions_by_arrival=repetitions_by_arrival,
    )
