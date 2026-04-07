from simulator.metrics import summarize_completion_times


def test_metrics_group_by_request_class():
    summary = summarize_completion_times(
        completion_records=[
            {"request_class": "short", "completion_time_s": 0.01},
            {"request_class": "long", "completion_time_s": 0.10},
        ]
    )
    assert summary.overall_mean_s == 0.055
    assert summary.by_class["short"].mean_s == 0.01
    assert summary.by_class["long"].mean_s == 0.10


def test_metrics_single_record_uses_value_for_percentiles():
    summary = summarize_completion_times(
        completion_records=[
            {"request_class": "short", "completion_time_s": 0.01},
        ]
    )
    assert summary.overall_mean_s == 0.01
    assert summary.p95_s == 0.01
    assert summary.p99_s == 0.01
    assert summary.by_class["short"].p95_s == 0.01
    assert summary.by_class["short"].p99_s == 0.01


def test_metrics_reports_overall_p90():
    summary = summarize_completion_times(
        completion_records=[
            {"request_class": "short", "completion_time_s": 0.01},
            {"request_class": "medium", "completion_time_s": 0.02},
            {"request_class": "long", "completion_time_s": 0.03},
            {"request_class": "long", "completion_time_s": 0.10},
        ]
    )
    assert summary.p90_s == 0.079
