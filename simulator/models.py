from dataclasses import dataclass, field


BYTES_PER_MB = 1024 * 1024


@dataclass(slots=True)
class RequestClass:
    name: str
    size_mb: int
    ratio: float


@dataclass(slots=True)
class RequestSsuFlow:
    request_id: int
    ssu_id: int
    total_bytes: int
    remaining_bytes: int
    served_bytes: int = 0


@dataclass(slots=True)
class Request:
    request_id: int
    request_class: RequestClass
    arrival_time_s: float
    flow_ids: list[tuple[int, int]] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        request_id: int,
        request_class: RequestClass,
        arrival_time_s: float,
    ) -> "Request":
        return cls(
            request_id=request_id,
            request_class=request_class,
            arrival_time_s=arrival_time_s,
        )


@dataclass(slots=True)
class MlfqRequestState:
    request_id: int
    level: int = 0
    consumed_service_s: float = 0.0
    last_boost_s: float = 0.0


@dataclass(slots=True)
class MlfqByteRequestState:
    request_id: int
    level: int = 0
    consumed_bytes: int = 0
    last_boost_s: float = 0.0


@dataclass(slots=True)
class ClassSummary:
    mean_s: float
    p95_s: float
    p99_s: float


@dataclass(slots=True)
class CompletionSummary:
    overall_mean_s: float
    p95_s: float
    p99_s: float
    by_class: dict[str, ClassSummary]


@dataclass(slots=True)
class ScenarioResult:
    scenario_name: str
    completed_request_count: int
    mean_completion_time_s: float
    throughput_gbps: float
    utilization: float
    completion_records: list[dict[str, float | str]] = field(default_factory=list)
