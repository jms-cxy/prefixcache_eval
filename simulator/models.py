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
    remaining_bytes: float
    served_bytes: float = 0.0


@dataclass(slots=True)
class Request:
    request_id: int
    request_class: RequestClass
    arrival_time_s: float
    total_bytes: int
    remaining_bytes: float
    start_time_s: float | None = None
    completion_time_s: float | None = None
    flow_ids: list[tuple[int, int]] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        request_id: int,
        request_class: RequestClass,
        arrival_time_s: float,
    ) -> "Request":
        total_bytes = request_class.size_mb * BYTES_PER_MB
        return cls(
            request_id=request_id,
            request_class=request_class,
            arrival_time_s=arrival_time_s,
            total_bytes=total_bytes,
            remaining_bytes=float(total_bytes),
        )


@dataclass(slots=True)
class MlfqRequestState:
    request_id: int
    level: int = 0
    consumed_service_s: float = 0.0
    last_boost_s: float = 0.0
    last_served_time_s: float = 0.0


@dataclass(slots=True)
class MlfqByteRequestState:
    request_id: int
    level: int = 0
    consumed_bytes: float = 0.0
    last_boost_s: float = 0.0
    last_served_time_s: float = 0.0


@dataclass(slots=True)
class ClassSummary:
    mean_s: float
    p95_s: float
    p99_s: float


@dataclass(slots=True)
class CompletionSummary:
    overall_mean_s: float
    p90_s: float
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
    completed_by_class: dict[str, int] = field(default_factory=dict)
    unfinished_request_count: int = 0
    unfinished_by_class: dict[str, int] = field(default_factory=dict)
    completion_records: list[dict[str, float | str]] = field(default_factory=list)
