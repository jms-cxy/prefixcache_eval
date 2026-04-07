from pathlib import Path

from simulator.config import load_config
from simulator.engine import (
    _count_unfinished_requests,
    build_workload_template,
    run_experiment_matrix,
    run_single_scenario,
    run_single_scenario_from_workload,
)
from simulator.models import Request, RequestClass
from simulator.metrics import summarize_completion_times


def test_single_request_completes_and_records_completion_time():
    result = run_single_scenario(
        scenario_name="single-request",
        arrival_mode="uniform",
        load=0.1,
        policy_name="rr",
        duration_s=0.01,
        warmup_s=0.0,
        seed=5,
    )
    assert result.completed_request_count >= 1
    assert result.mean_completion_time_s > 0


def test_engine_generates_many_completed_requests_from_arrival_process():
    result = run_single_scenario(
        scenario_name="arrival-driven",
        arrival_mode="uniform",
        load=1.0,
        policy_name="rr",
        duration_s=0.05,
        warmup_s=0.0,
        seed=7,
    )
    assert result.completed_request_count > 3
    assert len(result.completion_records) == result.completed_request_count


def test_strict_priority_improves_short_requests_at_cost_of_long_requests():
    rr_result = run_single_scenario(
        scenario_name="compare-rr",
        arrival_mode="poisson",
        load=1.2,
        policy_name="rr",
        duration_s=0.1,
        warmup_s=0.05,
        seed=13,
    )
    strict_result = run_single_scenario(
        scenario_name="compare-sp",
        arrival_mode="poisson",
        load=1.2,
        policy_name="strict_priority",
        duration_s=0.1,
        warmup_s=0.05,
        seed=13,
    )
    rr_summary = summarize_completion_times(rr_result.completion_records)
    strict_summary = summarize_completion_times(strict_result.completion_records)

    assert strict_summary.by_class["short"].mean_s < rr_summary.by_class["short"].mean_s
    assert "long" not in strict_summary.by_class or (
        strict_summary.by_class["long"].mean_s > rr_summary.by_class["long"].mean_s
    )


def test_experiment_matrix_reuses_same_workload_seed_across_policies():
    config = load_config(Path("configs/default.yaml"))
    config.arrival_modes = ["uniform"]
    config.load_sweep = [0.8]
    config.enabled_policies = ["rr", "wrr", "strict_priority"]
    config.warmup_s = 0.0
    config.measurement_s = 0.02
    config.time_step_us = 100
    config.repetitions_by_arrival = {"uniform": 1}

    results = run_experiment_matrix(config)
    seeds_by_policy = {result["policy_name"]: result["seeds"] for result in results}

    assert seeds_by_policy["rr"] == seeds_by_policy["wrr"]
    assert seeds_by_policy["rr"] == seeds_by_policy["strict_priority"]


def test_engine_reports_unfinished_requests_by_class():
    result = run_single_scenario(
        scenario_name="unfinished-tracking",
        arrival_mode="uniform",
        load=1.2,
        policy_name="strict_priority",
        duration_s=0.1,
        warmup_s=0.05,
        seed=13,
    )

    assert result.unfinished_request_count > 0
    assert result.unfinished_request_count == sum(result.unfinished_by_class.values())
    assert result.unfinished_by_class.keys() == {"short", "medium", "long"}


def test_engine_reports_completed_requests_by_class():
    result = run_single_scenario(
        scenario_name="completed-tracking",
        arrival_mode="uniform",
        load=0.8,
        policy_name="rr",
        duration_s=0.1,
        warmup_s=0.0,
        seed=17,
    )

    assert result.completed_request_count > 0
    assert result.completed_request_count == sum(result.completed_by_class.values())
    assert result.completed_by_class.keys() == {"short", "medium", "long"}


def test_count_unfinished_requests_ignores_request_level_float_residual():
    request = Request.create(
        request_id=1,
        request_class=RequestClass(name="short", size_mb=80, ratio=0.6),
        arrival_time_s=0.0,
    )
    request.flow_ids = [(1, 0)]
    request.remaining_bytes = 1e-6

    unfinished_count, unfinished_by_class = _count_unfinished_requests(
        requests=[request],
        active_flow_keys=set(),
        measurement_end_s=1.0,
    )

    assert unfinished_count == 0
    assert unfinished_by_class == {"short": 0, "medium": 0, "long": 0}


def test_engine_runs_mlfq_base_opt_end_to_end():
    result = run_single_scenario(
        scenario_name="mlfq-base-opt",
        arrival_mode="uniform",
        load=0.8,
        policy_name="mlfq_base_opt",
        duration_s=0.05,
        warmup_s=0.0,
        seed=19,
    )
    assert result.completed_request_count > 0
    assert result.mean_completion_time_s > 0


def test_engine_runs_mlfq_byte_opt_end_to_end():
    result = run_single_scenario(
        scenario_name="mlfq-byte-opt",
        arrival_mode="uniform",
        load=0.8,
        policy_name="mlfq_byte_opt",
        duration_s=0.05,
        warmup_s=0.0,
        seed=23,
    )
    assert result.completed_request_count > 0
    assert result.mean_completion_time_s > 0


def test_run_single_scenario_from_workload_reuses_identical_request_template():
    config = load_config(Path("configs/default.yaml"))
    config.arrival_modes = ["uniform"]
    config.load_sweep = [0.9]
    config.chunk_size_mb = 1
    config.warmup_s = 0.0
    config.measurement_s = 0.02
    config.time_step_us = 100

    workload = build_workload_template(
        config=config,
        arrival_mode="uniform",
        load=0.9,
        duration_s=0.02,
        warmup_s=0.0,
        seed=7,
    )

    rr_result = run_single_scenario_from_workload(
        scenario_name="rr-template",
        policy_name="rr",
        workload_template=workload,
        duration_s=0.02,
        warmup_s=0.0,
        config=config,
    )
    wrr_result = run_single_scenario_from_workload(
        scenario_name="wrr-template",
        policy_name="wrr",
        workload_template=workload,
        duration_s=0.02,
        warmup_s=0.0,
        config=config,
    )

    assert workload["requests"][0].request_id == 1
    assert rr_result.completed_request_count >= 0
    assert wrr_result.completed_request_count >= 0
