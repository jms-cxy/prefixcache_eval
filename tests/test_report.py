from report.html_renderer import render_report


def test_render_report_outputs_policy_summary_and_cdf():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "rr",
                "mean_completion_time_s": 0.01,
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.01}
                ],
            }
        ]
    )
    assert "rr" in html.lower()
    assert "cdf" in html.lower()
    assert "short-request average completion time" in html.lower()
    assert "medium-request average completion time" in html.lower()
    assert "long-request average completion time" in html.lower()


def test_render_report_groups_policies_by_scenario_for_cdf_comparison():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "rr",
                "mean_completion_time_s": 0.01,
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.01},
                    {"request_class": "medium", "completion_time_s": 0.02},
                ],
            },
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "mlfq",
                "mean_completion_time_s": 0.02,
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.03},
                    {"request_class": "long", "completion_time_s": 0.05},
                ],
            },
        ]
    )
    assert "rr" in html.lower()
    assert "mlfq" in html.lower()
    assert html.lower().count("all requests cdf") == 1
    assert html.lower().count("short cdf") == 1
    assert html.lower().count("medium cdf") == 1
    assert html.lower().count("long cdf") == 1


def test_render_report_includes_unfinished_request_counts():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "rr",
                "mean_completion_time_s": 0.01,
                "unfinished_request_count": 6,
                "unfinished_by_class": {
                    "short": 1,
                    "medium": 2,
                    "long": 3,
                },
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.01},
                    {"request_class": "medium", "completion_time_s": 0.02},
                ],
            }
        ]
    )
    assert "unfinished requests" in html.lower()
    assert "unfinished short requests" in html.lower()
    assert "unfinished medium requests" in html.lower()
    assert "unfinished long requests" in html.lower()


def test_render_report_includes_p90_and_completed_request_counts():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "rr",
                "mean_completion_time_s": 0.01,
                "completed_by_class": {
                    "short": 11,
                    "medium": 7,
                    "long": 2,
                },
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.01},
                    {"request_class": "short", "completion_time_s": 0.02},
                    {"request_class": "medium", "completion_time_s": 0.03},
                    {"request_class": "long", "completion_time_s": 0.10},
                ],
            }
        ]
    )
    assert "overall p90" in html.lower()
    assert "completed short requests" in html.lower()
    assert "completed medium requests" in html.lower()
    assert "completed long requests" in html.lower()


def test_render_report_outputs_wrr_search_sections():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "wrr_best",
                "mean_completion_time_s": 0.01,
                "completion_records": [
                    {"request_class": "short", "completion_time_s": 0.01}
                ],
            }
        ],
        config={
            "enabled_policies": ["rr", "strict_priority", "wrr_default", "wrr_best"]
        },
        generated_at="2026-04-06T12:00:00+08:00",
        report_metadata={
            "mode": "wrr_search",
            "candidate_ranking": [
                {
                    "weight_label": "8:2:1",
                    "score": 0.72,
                    "short_mean_s": 0.01,
                    "overall_mean_s": 0.02,
                    "p90_s": 0.03,
                    "completed_long_count": 4,
                    "unfinished_long_count": 1,
                }
            ],
            "best_candidate": {
                "weight_label": "8:2:1",
                "score": 0.72,
            },
            "default_weight_label": "10:4:2",
            "coarse_settings": {
                "arrival_modes": ["uniform", "poisson"],
                "load_sweep": [0.9, 1.0],
                "measurement_s": 2.0,
                "time_step_us": 100,
            },
            "fine_settings": {
                "arrival_modes": ["uniform", "poisson"],
                "load_sweep": [0.9, 1.0],
                "measurement_s": 5.0,
                "time_step_us": 100,
            },
        },
    )
    assert "wrr search overview" in html.lower()
    assert "candidate ranking" in html.lower()
    assert "final wrr comparison" in html.lower()
