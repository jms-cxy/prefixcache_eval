from simulator.allocator import allocate_bandwidth, filter_highest_priority_flows


def test_allocator_respects_global_and_ssu_caps():
    allocations = allocate_bandwidth(
        flows=[
            {"key": (1, 0), "ssu_id": 0, "weight": 1.0},
            {"key": (2, 0), "ssu_id": 0, "weight": 1.0},
            {"key": (3, 1), "ssu_id": 1, "weight": 1.0},
        ],
        global_cap_gbps=400,
        per_ssu_cap_gbps=50,
    )
    assert sum(allocations.values()) <= 400
    assert allocations[(1, 0)] + allocations[(2, 0)] <= 50
    assert allocations[(3, 1)] <= 50


def test_filter_highest_priority_flows_keeps_only_top_priority():
    flows = [
        {"key": (1, 0), "priority": 1},
        {"key": (2, 0), "priority": 3},
        {"key": (3, 1), "priority": 2},
        {"key": (4, 1), "priority": 3},
    ]

    assert filter_highest_priority_flows(flows) == [
        {"key": (2, 0), "priority": 3},
        {"key": (4, 1), "priority": 3},
    ]


def test_allocator_redistributes_global_capacity_after_local_throttling():
    allocations = allocate_bandwidth(
        flows=[
            {"key": (1, 0), "ssu_id": 0, "weight": 1.0},
            {"key": (2, 1), "ssu_id": 1, "weight": 1.0},
            {"key": (3, 1), "ssu_id": 1, "weight": 1.0},
        ],
        global_cap_gbps=100,
        per_ssu_cap_gbps=50,
    )
    assert round(sum(allocations.values()), 6) == 100
    assert round(allocations[(1, 0)], 6) == 50
    assert round(allocations[(2, 1)], 6) == 25
    assert round(allocations[(3, 1)], 6) == 25
