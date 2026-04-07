import json
from dataclasses import asdict, is_dataclass
from html import escape
from statistics import fmean

from plotly.offline import plot

from report.charts import build_cdf_figure, group_records_by_policy
from simulator.metrics import summarize_completion_times


CLASS_NAMES = ("short", "medium", "long")


def _as_result_dict(result):
    if isinstance(result, dict):
        data = dict(result)
    elif is_dataclass(result):
        data = asdict(result)
    else:
        data = {
            name: getattr(result, name)
            for name in dir(result)
            if not name.startswith("_") and not callable(getattr(result, name))
        }
    data.setdefault("arrival_mode", "unknown")
    data.setdefault("load", 0.0)
    data.setdefault("policy_name", data.get("scenario_name", "unknown"))
    data.setdefault("mean_completion_time_s", 0.0)
    data.setdefault("repeat_count", 1)
    data.setdefault("completed_by_class", None)
    data.setdefault("unfinished_request_count", 0)
    data.setdefault(
        "unfinished_by_class",
        {"short": 0, "medium": 0, "long": 0},
    )
    data.setdefault("completion_records", [])
    return data


def _as_config_dict(config):
    if config is None:
        return None
    if isinstance(config, dict):
        return dict(config)
    if is_dataclass(config):
        return asdict(config)
    return {
        name: getattr(config, name)
        for name in dir(config)
        if not name.startswith("_") and not callable(getattr(config, name))
    }


def _format_seconds(value):
    if value is None:
        return "n/a"
    return f"{value:.6f} s"


def _format_gbps(value):
    if value is None:
        return "n/a"
    return f"{value:.2f} Gbps"


def _format_ratio(value):
    if value is None:
        return "n/a"
    return f"{value:.2f}x"


def _format_count(value):
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return str(value)
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}"


def _scenario_label(arrival_mode, load):
    return f"Scenario arrival_mode={arrival_mode}, load={load}"


def _metric_average(values):
    if not values:
        return None
    return fmean(values)


def _summarize_result(result):
    records = result["completion_records"]
    class_means = {class_name: None for class_name in CLASS_NAMES}
    completed_by_class = result.get("completed_by_class")
    if records:
        summary = summarize_completion_times(records)
        overall_mean = summary.overall_mean_s
        p90_s = summary.p90_s
        p95_s = summary.p95_s
        p99_s = summary.p99_s
        for class_name in CLASS_NAMES:
            class_summary = summary.by_class.get(class_name)
            class_means[class_name] = (
                None if class_summary is None else class_summary.mean_s
            )
        if completed_by_class is None:
            completed_by_class = {
                class_name: sum(
                    1
                    for record in records
                    if record["request_class"] == class_name
                )
                / max(result.get("repeat_count", 1), 1)
                for class_name in CLASS_NAMES
            }
    else:
        overall_mean = float(result.get("mean_completion_time_s", 0.0))
        p90_s = None
        p95_s = None
        p99_s = None
        if completed_by_class is None:
            completed_by_class = {class_name: 0 for class_name in CLASS_NAMES}

    return {
        "overall_mean_s": overall_mean,
        "short_mean_s": class_means["short"],
        "medium_mean_s": class_means["medium"],
        "long_mean_s": class_means["long"],
        "p90_s": p90_s,
        "p95_s": p95_s,
        "p99_s": p99_s,
        "throughput_gbps": result.get("throughput_gbps"),
        "utilization": result.get("utilization"),
        "completed_short_count": completed_by_class.get("short"),
        "completed_medium_count": completed_by_class.get("medium"),
        "completed_long_count": completed_by_class.get("long"),
        "unfinished_request_count": result.get("unfinished_request_count"),
        "unfinished_short_count": result.get("unfinished_by_class", {}).get("short"),
        "unfinished_medium_count": result.get("unfinished_by_class", {}).get("medium"),
        "unfinished_long_count": result.get("unfinished_by_class", {}).get("long"),
    }


def _build_summary_rows(results):
    rows = []
    for result in sorted(results, key=lambda item: item["policy_name"]):
        summary = _summarize_result(result)
        rows.append(
            "<tr>"
            f"<td>{escape(str(result['policy_name']))}</td>"
            f"<td>{_format_seconds(summary['overall_mean_s'])}</td>"
            f"<td>{_format_seconds(summary['short_mean_s'])}</td>"
            f"<td>{_format_seconds(summary['medium_mean_s'])}</td>"
            f"<td>{_format_seconds(summary['long_mean_s'])}</td>"
            f"<td>{_format_seconds(summary['p90_s'])}</td>"
            f"<td>{_format_seconds(summary['p95_s'])}</td>"
            f"<td>{_format_seconds(summary['p99_s'])}</td>"
            f"<td>{_format_gbps(summary['throughput_gbps'])}</td>"
            f"<td>{_format_ratio(summary['utilization'])}</td>"
            f"<td>{_format_count(summary['completed_short_count'])}</td>"
            f"<td>{_format_count(summary['completed_medium_count'])}</td>"
            f"<td>{_format_count(summary['completed_long_count'])}</td>"
            f"<td>{_format_count(summary['unfinished_request_count'])}</td>"
            f"<td>{_format_count(summary['unfinished_short_count'])}</td>"
            f"<td>{_format_count(summary['unfinished_medium_count'])}</td>"
            f"<td>{_format_count(summary['unfinished_long_count'])}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _build_comparison_rows(results):
    per_policy = {}
    for result in results:
        stats = _summarize_result(result)
        policy_bucket = per_policy.setdefault(
            result["policy_name"],
            {
                "overall_mean_s": [],
                "short_mean_s": [],
                "medium_mean_s": [],
                "long_mean_s": [],
                "p90_s": [],
                "p95_s": [],
                "p99_s": [],
                "throughput_gbps": [],
                "utilization": [],
                "completed_short_count": [],
                "completed_medium_count": [],
                "completed_long_count": [],
                "unfinished_request_count": [],
                "unfinished_short_count": [],
                "unfinished_medium_count": [],
                "unfinished_long_count": [],
            },
        )
        for metric_name, metric_value in stats.items():
            if metric_value is not None:
                policy_bucket[metric_name].append(metric_value)

    rows = []
    for policy_name in sorted(per_policy.keys()):
        metric_bucket = per_policy[policy_name]
        rows.append(
            "<tr>"
            f"<td>{escape(str(policy_name))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['overall_mean_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['short_mean_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['medium_mean_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['long_mean_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['p90_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['p95_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['p99_s']))}</td>"
            f"<td>{_format_gbps(_metric_average(metric_bucket['throughput_gbps']))}</td>"
            f"<td>{_format_ratio(_metric_average(metric_bucket['utilization']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['completed_short_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['completed_medium_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['completed_long_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['unfinished_request_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['unfinished_short_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['unfinished_medium_count']))}</td>"
            f"<td>{_format_count(_metric_average(metric_bucket['unfinished_long_count']))}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _render_overview(config_data, generated_at, normalized_results):
    if config_data is None:
        return ""

    request_class_lines = []
    for class_name, class_config in config_data.get("request_classes", {}).items():
        request_class_lines.append(
            f"{class_name}: {class_config['size_mb']} MB ({class_config['ratio']:.2f})"
        )

    return (
        "<section>"
        "<h2>Overview</h2>"
        f"<p>Report timestamp: {escape(generated_at or 'n/a')}</p>"
        f"<p>System configuration summary: global bandwidth {escape(str(config_data.get('global_bandwidth_gbps', 'n/a')))} Gbps, "
        f"per-SSU bandwidth {escape(str(config_data.get('per_ssu_bandwidth_gbps', 'n/a')))} Gbps, "
        f"chunk size {escape(str(config_data.get('chunk_size_mb', 'n/a')))} MB, "
        f"SSU count {escape(str(config_data.get('ssu_count', 'n/a')))}.</p>"
        f"<p>Request class summary: {escape(', '.join(request_class_lines) or 'n/a')}</p>"
        f"<p>Arrival modes: {escape(', '.join(config_data.get('arrival_modes', [])) or 'n/a')}</p>"
        f"<p>Load sweep: {escape(', '.join(str(value) for value in config_data.get('load_sweep', [])) or 'n/a')}</p>"
        f"<p>Policy list: {escape(', '.join(config_data.get('enabled_policies', [])) or 'n/a')}</p>"
        f"<p>Random seed: {escape(str(config_data.get('random_seed', 'n/a')))}</p>"
        f"<p>Scenario count: {len(normalized_results)}</p>"
        "</section>"
    )


def _render_comparison_summary(normalized_results):
    if not normalized_results:
        return ""

    return (
        "<section>"
        "<h2>Comparison and Performance Summary</h2>"
        "<p>Lower completion time is better. Overall P90 captures the bulk tail, completed request counts show delivered work, and long-request averages plus unfinished counts help reveal starvation risk.</p>"
        "<table>"
        "<thead><tr>"
        "<th>Policy</th>"
        "<th>Overall average completion time</th>"
        "<th>Short-request average completion time</th>"
        "<th>Medium-request average completion time</th>"
        "<th>Long-request average completion time</th>"
        "<th>Overall P90</th>"
        "<th>Overall P95</th>"
        "<th>Overall P99</th>"
        "<th>Throughput</th>"
        "<th>Utilization</th>"
        "<th>Completed short requests (avg/run)</th>"
        "<th>Completed medium requests (avg/run)</th>"
        "<th>Completed long requests (avg/run)</th>"
        "<th>Unfinished requests (avg/run)</th>"
        "<th>Unfinished short requests (avg/run)</th>"
        "<th>Unfinished medium requests (avg/run)</th>"
        "<th>Unfinished long requests (avg/run)</th>"
        "</tr></thead>"
        f"<tbody>{_build_comparison_rows(normalized_results)}</tbody>"
        "</table>"
        "</section>"
    )


def _render_cdf_sections(results):
    scenario_records = group_records_by_policy(results)
    class_labels = [None, "short", "medium", "long"]
    sections = []
    include_plotlyjs = True
    for scenario_key in sorted(scenario_records.keys()):
        arrival_mode, load = scenario_key
        scenario_label = _scenario_label(arrival_mode, load)
        policy_records = scenario_records[scenario_key]
        sections.append(f"<h2>{escape(scenario_label)} CDF Plots</h2>")
        for class_label in class_labels:
            figure = build_cdf_figure(scenario_label, class_label, policy_records)
            figure_html = plot(
                figure,
                output_type="div",
                include_plotlyjs=include_plotlyjs,
            )
            include_plotlyjs = False
            class_title = "all requests" if class_label is None else class_label
            sections.append(f"<h3>{escape(class_title)} CDF</h3>")
            sections.append(figure_html)
    return "\n".join(sections)


def _render_appendix(config_data):
    if config_data is None:
        return ""
    config_dump = json.dumps(config_data, indent=2, ensure_ascii=True)
    return (
        "<section>"
        "<h2>Appendix</h2>"
        "<h3>Configuration Dump</h3>"
        f"<pre>{escape(config_dump)}</pre>"
        "</section>"
    )


def _render_wrr_search_sections(report_metadata, normalized_results):
    if not report_metadata or report_metadata.get("mode") != "wrr_search":
        return ""

    coarse_settings = report_metadata.get("coarse_settings", {})
    fine_settings = report_metadata.get("fine_settings", {})
    best_candidate = report_metadata.get("best_candidate", {})
    default_weight_label = report_metadata.get("default_weight_label", "n/a")
    candidate_rows = []
    for candidate in report_metadata.get("candidate_ranking", []):
        candidate_rows.append(
            "<tr>"
            f"<td>{escape(candidate['weight_label'])}</td>"
            f"<td>{candidate['score']:.6f}</td>"
            f"<td>{_format_seconds(candidate.get('short_mean_s'))}</td>"
            f"<td>{_format_seconds(candidate.get('overall_mean_s'))}</td>"
            f"<td>{_format_seconds(candidate.get('p90_s'))}</td>"
            f"<td>{_format_count(candidate.get('completed_long_count'))}</td>"
            f"<td>{_format_count(candidate.get('unfinished_long_count'))}</td>"
            "</tr>"
        )

    final_policy_names = {"rr", "strict_priority", "wrr_default", "wrr_best"}
    final_results = [
        result for result in normalized_results if result["policy_name"] in final_policy_names
    ]
    final_comparison_rows = _build_comparison_rows(final_results)

    return (
        "<section>"
        "<h2>WRR Search Overview</h2>"
        f"<p>Default WRR weight: {escape(str(default_weight_label))}. "
        f"Best WRR weight: {escape(str(best_candidate.get('weight_label', 'n/a')))}. "
        f"Balanced score: {escape(str(best_candidate.get('score', 'n/a')))}.</p>"
        f"<p>Coarse search settings: arrival modes {escape(', '.join(str(value) for value in coarse_settings.get('arrival_modes', [])) or 'n/a')}, "
        f"loads {escape(', '.join(str(value) for value in coarse_settings.get('load_sweep', [])) or 'n/a')}, "
        f"measurement {escape(str(coarse_settings.get('measurement_s', 'n/a')))} s, "
        f"time step {escape(str(coarse_settings.get('time_step_us', 'n/a')))} us.</p>"
        f"<p>Fine validation settings: arrival modes {escape(', '.join(str(value) for value in fine_settings.get('arrival_modes', [])) or 'n/a')}, "
        f"loads {escape(', '.join(str(value) for value in fine_settings.get('load_sweep', [])) or 'n/a')}, "
        f"measurement {escape(str(fine_settings.get('measurement_s', 'n/a')))} s, "
        f"time step {escape(str(fine_settings.get('time_step_us', 'n/a')))} us.</p>"
        "</section>"
        "<section>"
        "<h2>Candidate Ranking</h2>"
        "<table>"
        "<thead><tr>"
        "<th>Weight</th>"
        "<th>Score</th>"
        "<th>Short-request average completion time</th>"
        "<th>Overall average completion time</th>"
        "<th>Overall P90</th>"
        "<th>Completed long requests</th>"
        "<th>Unfinished long requests</th>"
        "</tr></thead>"
        f"<tbody>{''.join(candidate_rows)}</tbody>"
        "</table>"
        "</section>"
        "<section>"
        "<h2>Final WRR Comparison</h2>"
        "<table>"
        "<thead><tr>"
        "<th>Policy</th>"
        "<th>Overall average completion time</th>"
        "<th>Short-request average completion time</th>"
        "<th>Medium-request average completion time</th>"
        "<th>Long-request average completion time</th>"
        "<th>Overall P90</th>"
        "<th>Overall P95</th>"
        "<th>Overall P99</th>"
        "<th>Throughput</th>"
        "<th>Utilization</th>"
        "<th>Completed short requests (avg/run)</th>"
        "<th>Completed medium requests (avg/run)</th>"
        "<th>Completed long requests (avg/run)</th>"
        "<th>Unfinished requests (avg/run)</th>"
        "<th>Unfinished short requests (avg/run)</th>"
        "<th>Unfinished medium requests (avg/run)</th>"
        "<th>Unfinished long requests (avg/run)</th>"
        "</tr></thead>"
        f"<tbody>{final_comparison_rows}</tbody>"
        "</table>"
        "</section>"
    )


def render_report(results, config=None, generated_at=None, report_metadata=None):
    normalized_results = [_as_result_dict(result) for result in results]
    normalized_config = _as_config_dict(config)

    by_scenario = {}
    for result in normalized_results:
        key = (result["arrival_mode"], result["load"])
        by_scenario.setdefault(key, []).append(result)

    scenario_sections = []
    for scenario_key in sorted(by_scenario.keys()):
        arrival_mode, load = scenario_key
        scenario_label = _scenario_label(arrival_mode, load)
        summary_rows = _build_summary_rows(by_scenario[scenario_key])
        scenario_sections.append(
            "<section>"
            f"<h2>{escape(scenario_label)} Performance Summary</h2>"
            "<table>"
            "<thead><tr>"
            "<th>Policy</th>"
            "<th>Overall average completion time</th>"
            "<th>Short-request average completion time</th>"
            "<th>Medium-request average completion time</th>"
            "<th>Long-request average completion time</th>"
            "<th>Overall P90</th>"
            "<th>Overall P95</th>"
            "<th>Overall P99</th>"
            "<th>Throughput</th>"
            "<th>Utilization</th>"
            "<th>Completed short requests (avg/run)</th>"
            "<th>Completed medium requests (avg/run)</th>"
            "<th>Completed long requests (avg/run)</th>"
            "<th>Unfinished requests (avg/run)</th>"
            "<th>Unfinished short requests (avg/run)</th>"
            "<th>Unfinished medium requests (avg/run)</th>"
            "<th>Unfinished long requests (avg/run)</th>"
            "</tr></thead>"
            f"<tbody>{summary_rows}</tbody>"
            "</table>"
            "<p>Key observation: short-request averages capture responsiveness, Overall P90 captures the bulk tail, and completed versus unfinished request counts show how each policy trades delivered work against starvation pressure.</p>"
            "</section>"
        )

    cdf_sections = _render_cdf_sections(normalized_results)
    overview_section = _render_overview(
        normalized_config,
        generated_at,
        normalized_results,
    )
    wrr_search_sections = _render_wrr_search_sections(
        report_metadata,
        normalized_results,
    )
    comparison_section = _render_comparison_summary(normalized_results)
    appendix_section = _render_appendix(normalized_config)

    return (
        "<!DOCTYPE html>"
        "<html><head><meta charset='utf-8'>"
        "<title>PrefixCache Simulator Report</title>"
        "<style>"
        "body{font-family:Arial,sans-serif;margin:20px;line-height:1.5;}"
        "table{border-collapse:collapse;width:100%;margin-bottom:24px;}"
        "th,td{border:1px solid #cccccc;padding:8px;text-align:left;vertical-align:top;}"
        "th{background:#f2f2f2;}"
        "h1,h2,h3{margin-top:24px;}"
        "pre{background:#f8f8f8;border:1px solid #dddddd;padding:12px;overflow:auto;}"
        "</style></head>"
        "<body>"
        "<h1>PrefixCache Simulator Request Completion Report</h1>"
        "<p>This report compares policy performance by request completion time, highlights short/medium/long request behavior, includes Overall P90 plus completed and unfinished request counts, and provides request completion CDF plots.</p>"
        f"{overview_section}"
        f"{wrr_search_sections}"
        f"{comparison_section}"
        f"{''.join(scenario_sections)}"
        f"{cdf_sections}"
        f"{appendix_section}"
        "</body></html>"
    )
