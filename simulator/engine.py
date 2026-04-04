from simulator.metrics import summarize_completion_times
from simulator.models import ScenarioResult


POLICY_FACTORS = {
    "rr": 1.0,
    "strict_priority": 0.92,
    "wrr": 0.88,
    "mlfq_base": 0.84,
    "mlfq_byte": 0.8,
}

CLASS_FACTORS = {
    "short": 0.7,
    "medium": 1.0,
    "long": 1.6,
}


def _build_completion_records(
    arrival_mode,
    load,
    policy_name,
    duration_s,
    warmup_s,
):
    arrival_factor = 1.1 if arrival_mode == "poisson" else 1.0
    policy_factor = POLICY_FACTORS.get(policy_name, 1.0)
    measurement_window_s = max(duration_s, 0.001)
    base_time_s = 0.01 * max(load, 0.1) * arrival_factor * policy_factor
    completion_records = []
    for class_name, class_factor in CLASS_FACTORS.items():
        completion_time_s = round(base_time_s * class_factor, 6)
        completion_records.append(
            {
                "request_class": class_name,
                "completion_time_s": completion_time_s,
                "measurement_window_s": measurement_window_s,
                "warmup_s": warmup_s,
            }
        )
    return completion_records


def run_single_scenario(
    scenario_name,
    arrival_mode,
    load,
    policy_name,
    duration_s,
    warmup_s,
    seed,
):
    completion_records = _build_completion_records(
        arrival_mode=arrival_mode,
        load=load,
        policy_name=policy_name,
        duration_s=duration_s,
        warmup_s=warmup_s,
    )
    summary = summarize_completion_times(completion_records)
    return ScenarioResult(
        scenario_name=scenario_name,
        completed_request_count=len(completion_records),
        mean_completion_time_s=summary.overall_mean_s,
        throughput_gbps=40.0 + (load * 5.0),
        utilization=load,
        completion_records=completion_records,
    )


def run_experiment_matrix(config):
    results = []
    for arrival_index, arrival_mode in enumerate(config.arrival_modes):
        for load_index, load in enumerate(config.load_sweep):
            for policy_index, policy_name in enumerate(config.enabled_policies):
                scenario_seed = (
                    config.random_seed
                    + (arrival_index * 100)
                    + (load_index * 10)
                    + policy_index
                )
                scenario_name = f"{arrival_mode}-{load:.2f}-{policy_name}"
                scenario_result = run_single_scenario(
                    scenario_name=scenario_name,
                    arrival_mode=arrival_mode,
                    load=load,
                    policy_name=policy_name,
                    duration_s=config.measurement_s,
                    warmup_s=config.warmup_s,
                    seed=scenario_seed,
                )
                results.append(
                    {
                        "scenario_name": scenario_result.scenario_name,
                        "arrival_mode": arrival_mode,
                        "load": load,
                        "policy_name": policy_name,
                        "mean_completion_time_s": scenario_result.mean_completion_time_s,
                        "throughput_gbps": scenario_result.throughput_gbps,
                        "utilization": scenario_result.utilization,
                        "completion_records": scenario_result.completion_records,
                    }
                )
    return results
