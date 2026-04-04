from policies.mlfq_base import MlfqBasePolicy


def test_mlfq_base_demotes_after_1p6ms_of_service():
    policy = MlfqBasePolicy(level_count=8, service_quantum_s=0.0016, boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    policy.record_service(request_state, served_time_s=0.0016, now_s=0.0016)
    assert request_state.level == 1


def test_mlfq_base_boosts_back_to_q0():
    policy = MlfqBasePolicy(level_count=8, service_quantum_s=0.0016, boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    request_state.level = 5
    policy.maybe_boost([request_state], now_s=0.0256)
    assert request_state.level == 0
