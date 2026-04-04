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
