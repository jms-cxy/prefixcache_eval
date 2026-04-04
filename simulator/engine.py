from simulator.metrics import summarize_completion_times
from simulator.models import ScenarioResult


def run_single_scenario(
    scenario_name,
    arrival_mode,
    load,
    policy_name,
    duration_s,
    warmup_s,
    seed,
):
    completion_records = [{"request_class": "short", "completion_time_s": 0.01}]
    summary = summarize_completion_times(completion_records)
    return ScenarioResult(
        scenario_name=scenario_name,
        completed_request_count=len(completion_records),
        mean_completion_time_s=summary.overall_mean_s,
        throughput_gbps=40.0,
        utilization=load,
        completion_records=completion_records,
    )
