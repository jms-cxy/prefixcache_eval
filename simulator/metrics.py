from statistics import mean, quantiles

from simulator.models import ClassSummary, CompletionSummary


def _percentile(values: list[float], percentile_index: int) -> float:
    if len(values) == 1:
        return values[0]
    return quantiles(values, n=100, method="inclusive")[percentile_index]


def summarize_completion_times(completion_records):
    if not completion_records:
        return CompletionSummary(
            overall_mean_s=0.0,
            p90_s=0.0,
            p95_s=0.0,
            p99_s=0.0,
            by_class={},
        )
    values = [record["completion_time_s"] for record in completion_records]
    overall_mean = mean(values)
    by_class = {}
    for class_name in ("short", "medium", "long"):
        class_values = [
            record["completion_time_s"]
            for record in completion_records
            if record["request_class"] == class_name
        ]
        if not class_values:
            continue
        by_class[class_name] = ClassSummary(
            mean_s=mean(class_values),
            p95_s=_percentile(class_values, 94),
            p99_s=_percentile(class_values, 98),
        )
    return CompletionSummary(
        overall_mean_s=overall_mean,
        p90_s=_percentile(values, 89),
        p95_s=_percentile(values, 94),
        p99_s=_percentile(values, 98),
        by_class=by_class,
    )
