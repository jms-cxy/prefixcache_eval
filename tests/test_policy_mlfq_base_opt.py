from policies.mlfq_base_opt import MlfqBaseOptPolicy


def test_mlfq_base_opt_demotes_after_current_level_quantum():
    policy = MlfqBaseOptPolicy(
        level_quanta_s=[0.0016, 0.0032],
        boost_interval_s=0.0512,
        aging_threshold_s=0.0064,
        same_level_class_weights={"short": 4, "medium": 2, "long": 1},
    )
    request_state = policy.initialize_request_state(request_id=1, now_s=0.0)

    policy.record_service(request_state, served_time_s=0.0016, now_s=0.0016)

    assert request_state.level == 1
    assert request_state.last_served_time_s == 0.0016


def test_mlfq_base_opt_uses_same_level_class_weights():
    policy = MlfqBaseOptPolicy(
        level_quanta_s=[0.0016, 0.0032],
        boost_interval_s=0.0512,
        aging_threshold_s=0.0064,
        same_level_class_weights={"short": 4, "medium": 2, "long": 1},
    )
    first = policy.initialize_request_state(request_id=1, now_s=0.0)
    second = policy.initialize_request_state(request_id=2, now_s=0.0)
    third = policy.initialize_request_state(request_id=3, now_s=0.0)
    third.level = 1
    decision = policy.build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "short", "ssu_id": 0},
            {"request_id": 2, "request_class": "long", "ssu_id": 0},
            {"request_id": 3, "request_class": "medium", "ssu_id": 0},
        ],
        request_states={1: first, 2: second, 3: third},
    )

    assert decision.weights[(1, 0)] == 4
    assert decision.weights[(2, 0)] == 1
    assert decision.priorities[(1, 0)] > decision.priorities[(3, 0)]


def test_mlfq_base_opt_promotes_waiting_request():
    policy = MlfqBaseOptPolicy(
        level_quanta_s=[0.0016, 0.0032, 0.0064],
        boost_interval_s=0.0512,
        aging_threshold_s=0.0064,
        same_level_class_weights={"short": 4, "medium": 2, "long": 1},
    )
    request_state = policy.initialize_request_state(request_id=1, now_s=0.0)
    request_state.level = 2

    policy.maybe_promote_waiting({1: request_state}, now_s=0.0064)

    assert request_state.level == 1
    assert request_state.last_served_time_s == 0.0064
