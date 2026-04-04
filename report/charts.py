from collections import defaultdict

import plotly.graph_objects as go


def _extract_completion_times(completion_records, request_class=None):
    completion_times = []
    for record in completion_records:
        if request_class is not None and record.get("request_class") != request_class:
            continue
        completion_times.append(float(record["completion_time_s"]))
    completion_times.sort()
    return completion_times


def prepare_cdf_points(completion_records, request_class=None):
    completion_times = _extract_completion_times(completion_records, request_class)
    total = len(completion_times)
    if total == 0:
        return [], []
    cdf_values = [(index + 1) / total for index in range(total)]
    return completion_times, cdf_values


def build_cdf_figure(scenario_label, class_label, records_by_policy):
    figure = go.Figure()
    for policy_name, completion_records in sorted(records_by_policy.items()):
        x_values, y_values = prepare_cdf_points(completion_records, class_label)
        if not x_values:
            continue
        figure.add_trace(
            go.Scatter(
                x=x_values,
                y=y_values,
                mode="lines",
                name=policy_name,
            )
        )

    class_title = "all requests" if class_label is None else class_label
    figure.update_layout(
        title=f"{scenario_label} - {class_title} completion-time CDF",
        xaxis_title="Completion time (s)",
        yaxis_title="CDF",
        template="plotly_white",
    )

    if not figure.data:
        figure.add_annotation(
            text="No completion records available",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
        )
    return figure


def group_records_by_policy(results):
    grouped_records = defaultdict(lambda: defaultdict(list))
    for result in results:
        scenario_key = (result["arrival_mode"], result["load"])
        grouped_records[scenario_key][result["policy_name"]] = result["completion_records"]
    return grouped_records
