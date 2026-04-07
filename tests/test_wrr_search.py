from pathlib import Path

from simulator.config import load_config
from simulator.wrr_search import (
    build_final_policy_results,
    compute_candidate_score,
    filter_ranked_candidates,
    format_weight_label,
    generate_wrr_candidates,
    rank_candidates,
    run_wrr_weight_search,
)


def test_generate_wrr_candidates_uses_normalized_search_space():
    candidates = generate_wrr_candidates()

    assert {"short": 4, "medium": 1, "long": 1} in candidates
    assert {"short": 12, "medium": 5, "long": 1} in candidates
    assert all(item["short"] >= item["medium"] >= item["long"] for item in candidates)


def test_candidate_score_prefers_lower_balanced_ratios():
    rr_metrics = {
        "short_mean_s": 1.0,
        "overall_mean_s": 1.0,
        "p90_s": 1.0,
        "unfinished_long_count": 10,
    }
    candidate_metrics = {
        "short_mean_s": 0.5,
        "overall_mean_s": 0.8,
        "p90_s": 0.7,
        "unfinished_long_count": 8,
    }

    assert compute_candidate_score(candidate_metrics, rr_metrics) < 1.0


def test_filter_candidates_drops_long_tail_regressions():
    kept = filter_ranked_candidates(
        ranked_candidates=[
            {"weight_label": "8:2:1", "score": 0.8, "max_unfinished_long_ratio": 1.4},
            {"weight_label": "12:1:1", "score": 0.6, "max_unfinished_long_ratio": 1.7},
        ],
        top_k=2,
    )

    assert [item["weight_label"] for item in kept] == ["8:2:1"]


def test_format_weight_label_uses_short_medium_long_order():
    assert format_weight_label({"short": 8, "medium": 2, "long": 1}) == "8:2:1"


def test_build_final_policy_results_only_keeps_rr_sp_default_best():
    results = build_final_policy_results(
        baseline_results=[
            {"policy_name": "rr"},
            {"policy_name": "strict_priority"},
            {"policy_name": "wrr_default"},
        ],
        best_wrr_results=[{"policy_name": "wrr_best"}],
    )

    assert [item["policy_name"] for item in results] == [
        "rr",
        "strict_priority",
        "wrr_default",
        "wrr_best",
    ]


def test_build_final_policy_results_preserves_each_scenario():
    results = build_final_policy_results(
        baseline_results=[
            {"arrival_mode": "uniform", "load": 0.9, "policy_name": "rr"},
            {"arrival_mode": "uniform", "load": 0.9, "policy_name": "strict_priority"},
            {"arrival_mode": "uniform", "load": 0.9, "policy_name": "wrr_default"},
            {"arrival_mode": "poisson", "load": 1.0, "policy_name": "rr"},
            {"arrival_mode": "poisson", "load": 1.0, "policy_name": "strict_priority"},
            {"arrival_mode": "poisson", "load": 1.0, "policy_name": "wrr_default"},
        ],
        best_wrr_results=[
            {"arrival_mode": "uniform", "load": 0.9, "policy_name": "wrr_best"},
            {"arrival_mode": "poisson", "load": 1.0, "policy_name": "wrr_best"},
        ],
    )

    assert [
        (item["arrival_mode"], item["load"], item["policy_name"])
        for item in results
    ] == [
        ("uniform", 0.9, "rr"),
        ("uniform", 0.9, "strict_priority"),
        ("uniform", 0.9, "wrr_default"),
        ("uniform", 0.9, "wrr_best"),
        ("poisson", 1.0, "rr"),
        ("poisson", 1.0, "strict_priority"),
        ("poisson", 1.0, "wrr_default"),
        ("poisson", 1.0, "wrr_best"),
    ]


def test_rank_candidates_returns_top_k_sorted_by_score():
    ranked = rank_candidates(
        [
            {"weight_label": "10:2:1", "score": 0.9, "max_unfinished_long_ratio": 1.1},
            {"weight_label": "8:2:1", "score": 0.7, "max_unfinished_long_ratio": 1.0},
        ],
        top_k=1,
    )

    assert ranked[0]["weight_label"] == "8:2:1"


def test_run_wrr_weight_search_returns_final_policy_results():
    coarse_config = load_config(Path("configs/default.yaml"))
    coarse_config.arrival_modes = ["uniform"]
    coarse_config.load_sweep = [0.9]
    coarse_config.chunk_size_mb = 1
    coarse_config.warmup_s = 0.0
    coarse_config.measurement_s = 0.01
    coarse_config.time_step_us = 100
    coarse_config.repetitions_by_arrival = {"uniform": 1}

    fine_config = load_config(Path("configs/default.yaml"))
    fine_config.arrival_modes = ["uniform"]
    fine_config.load_sweep = [0.9]
    fine_config.chunk_size_mb = 1
    fine_config.warmup_s = 0.0
    fine_config.measurement_s = 0.01
    fine_config.time_step_us = 100
    fine_config.repetitions_by_arrival = {"uniform": 1}

    result = run_wrr_weight_search(coarse_config=coarse_config, fine_config=fine_config)

    assert "best_candidate" in result
    assert [item["policy_name"] for item in result["final_results"]] == [
        "rr",
        "strict_priority",
        "wrr_default",
        "wrr_best",
    ]
