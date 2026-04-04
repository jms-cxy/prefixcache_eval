from policies.mlfq_byte import MlfqBytePolicy


def test_mlfq_byte_demotes_after_budget_consumption():
    policy = MlfqBytePolicy(level_budgets_mb=[10, 20, 40, 80, 160, 320, 640], boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    policy.record_service(request_state, served_bytes=10 * 1024 * 1024, now_s=0.001)
    assert request_state.level == 1


def test_mlfq_byte_boosts_back_to_q0():
    policy = MlfqBytePolicy(level_budgets_mb=[10, 20, 40, 80, 160, 320, 640], boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    request_state.level = 6
    policy.maybe_boost([request_state], now_s=0.0256)
    assert request_state.level == 0
