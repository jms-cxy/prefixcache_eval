from simulator.engine import run_single_scenario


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
