from dataclasses import asdict, is_dataclass
from html import escape

from plotly.offline import plot

from report.charts import build_cdf_figure, group_records_by_policy
from simulator.metrics import summarize_completion_times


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


def _format_seconds(value):
    if value is None:
        return "n/a"
    return f"{value:.6f} s"


def _scenario_label(arrival_mode, load):
    return f"Scenario arrival_mode={arrival_mode}, load={load}"


def _build_summary_rows(results):
    rows = []
    for result in sorted(results, key=lambda item: item["policy_name"]):
        records = result["completion_records"]
        class_means = {"short": None, "medium": None, "long": None}
        if records:
            summary = summarize_completion_times(records)
            overall_mean = summary.overall_mean_s
            for class_name in class_means:
                class_summary = summary.by_class.get(class_name)
                class_means[class_name] = None if class_summary is None else class_summary.mean_s
        else:
            overall_mean = float(result["mean_completion_time_s"])
        rows.append(
            "<tr>"
            f"<td>{escape(str(result['policy_name']))}</td>"
            f"<td>{_format_seconds(overall_mean)}</td>"
            f"<td>{_format_seconds(class_means['short'])}</td>"
            f"<td>{_format_seconds(class_means['medium'])}</td>"
            f"<td>{_format_seconds(class_means['long'])}</td>"
            "</tr>"
        )
    return "\n".join(rows)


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


def render_report(results):
    normalized_results = [_as_result_dict(result) for result in results]
    by_scenario = {}
    for result in normalized_results:
        key = (result["arrival_mode"], result["load"])
        by_scenario.setdefault(key, []).append(result)

    summary_sections = []
    for scenario_key in sorted(by_scenario.keys()):
        arrival_mode, load = scenario_key
        scenario_label = _scenario_label(arrival_mode, load)
        summary_rows = _build_summary_rows(by_scenario[scenario_key])
        summary_sections.append(
            "<section>"
            f"<h2>{escape(scenario_label)} Performance Summary</h2>"
            "<table>"
            "<thead><tr>"
            "<th>Policy</th>"
            "<th>Overall average completion time</th>"
            "<th>Short-request average completion time</th>"
            "<th>Medium-request average completion time</th>"
            "<th>Long-request average completion time</th>"
            "</tr></thead>"
            f"<tbody>{summary_rows}</tbody>"
            "</table>"
            "</section>"
        )

    cdf_sections = _render_cdf_sections(normalized_results)
    return (
        "<!DOCTYPE html>"
        "<html><head><meta charset='utf-8'>"
        "<title>PrefixCache Simulator Report</title>"
        "<style>"
        "body{font-family:Arial,sans-serif;margin:20px;}"
        "table{border-collapse:collapse;width:100%;margin-bottom:24px;}"
        "th,td{border:1px solid #cccccc;padding:8px;text-align:left;}"
        "th{background:#f2f2f2;}"
        "h1,h2,h3{margin-top:24px;}"
        "</style></head>"
        "<body>"
        "<h1>PrefixCache Simulator Request Completion Report</h1>"
        "<p>This report compares policy performance by short, medium, and long request average completion times and includes request completion CDF plots.</p>"
        f"{''.join(summary_sections)}"
        f"{cdf_sections}"
        "</body></html>"
    )
