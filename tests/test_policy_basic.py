from policies.rr import RoundRobinPolicy
from policies.strict_priority import StrictPriorityPolicy
from policies.wrr import WeightedRoundRobinPolicy


def test_rr_assigns_equal_weights():
    decision = RoundRobinPolicy().build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "short", "ssu_id": 0},
            {"request_id": 2, "request_class": "long", "ssu_id": 0},
        ]
    )
    assert decision.weights == {(1, 0): 1.0, (2, 0): 1.0}


def test_strict_priority_ranks_shortest_class_highest():
    decision = StrictPriorityPolicy().build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "long", "ssu_id": 0},
            {"request_id": 2, "request_class": "short", "ssu_id": 0},
        ]
    )
    assert decision.priorities[(2, 0)] > decision.priorities[(1, 0)]


def test_wrr_uses_class_weight_map():
    decision = WeightedRoundRobinPolicy(
        {"short": 10, "medium": 4, "long": 2}
    ).build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "short", "ssu_id": 0},
            {"request_id": 2, "request_class": "long", "ssu_id": 0},
        ]
    )
    assert decision.weights[(1, 0)] == 10
    assert decision.weights[(2, 0)] == 2
