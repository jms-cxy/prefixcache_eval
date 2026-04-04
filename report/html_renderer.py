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


def _scenario_label(arrival_mode, load):
    return f"Scenario arrival_mode={arrival_mode}, load={load}"


def _metric_average(values):
    if not values:
        return None
    return fmean(values)


def _summarize_result(result):
    records = result["completion_records"]
    class_means = {class_name: None for class_name in CLASS_NAMES}
    if records:
        summary = summarize_completion_times(records)
        overall_mean = summary.overall_mean_s
        p95_s = summary.p95_s
        p99_s = summary.p99_s
        for class_name in CLASS_NAMES:
            class_summary = summary.by_class.get(class_name)
            class_means[class_name] = (
                None if class_summary is None else class_summary.mean_s
            )
    else:
        overall_mean = float(result.get("mean_completion_time_s", 0.0))
        p95_s = None
        p99_s = None

    return {
        "overall_mean_s": overall_mean,
        "short_mean_s": class_means["short"],
        "medium_mean_s": class_means["medium"],
        "long_mean_s": class_means["long"],
        "p95_s": p95_s,
        "p99_s": p99_s,
        "throughput_gbps": result.get("throughput_gbps"),
        "utilization": result.get("utilization"),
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
            f"<td>{_format_seconds(summary['p95_s'])}</td>"
            f"<td>{_format_seconds(summary['p99_s'])}</td>"
            f"<td>{_format_gbps(summary['throughput_gbps'])}</td>"
            f"<td>{_format_ratio(summary['utilization'])}</td>"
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
                "p95_s": [],
                "p99_s": [],
                "throughput_gbps": [],
                "utilization": [],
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
            f"<td>{_format_seconds(_metric_average(metric_bucket['p95_s']))}</td>"
            f"<td>{_format_seconds(_metric_average(metric_bucket['p99_s']))}</td>"
            f"<td>{_format_gbps(_metric_average(metric_bucket['throughput_gbps']))}</td>"
            f"<td>{_format_ratio(_metric_average(metric_bucket['utilization']))}</td>"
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
        "<p>Lower completion time is better. Long-request averages and tail percentiles help reveal starvation risk, while short-request averages capture latency sensitivity.</p>"
        "<table>"
        "<thead><tr>"
        "<th>Policy</th>"
        "<th>Overall average completion time</th>"
        "<th>Short-request average completion time</th>"
        "<th>Medium-request average completion time</th>"
        "<th>Long-request average completion time</th>"
        "<th>Overall P95</th>"
        "<th>Overall P99</th>"
        "<th>Throughput</th>"
        "<th>Utilization</th>"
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


def render_report(results, config=None, generated_at=None):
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
            "<th>Overall P95</th>"
            "<th>Overall P99</th>"
            "<th>Throughput</th>"
            "<th>Utilization</th>"
            "</tr></thead>"
            f"<tbody>{summary_rows}</tbody>"
            "</table>"
            "<p>Key observation: short-request averages capture responsiveness, while medium/long averages and long-tail CDFs show how each policy trades mean latency against starvation pressure.</p>"
            "</section>"
        )

    cdf_sections = _render_cdf_sections(normalized_results)
    overview_section = _render_overview(
        normalized_config,
        generated_at,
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
        "<p>This report compares policy performance by request completion time, highlights short/medium/long request behavior, and includes request completion CDF plots.</p>"
        f"{overview_section}"
        f"{comparison_section}"
        f"{''.join(scenario_sections)}"
        f"{cdf_sections}"
        f"{appendix_section}"
        "</body></html>"
    )
