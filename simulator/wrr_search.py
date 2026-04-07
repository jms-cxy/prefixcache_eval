from copy import deepcopy
from dataclasses import asdict
from statistics import fmean

from simulator.engine import build_workload_template, run_single_scenario_from_workload
from simulator.metrics import summarize_completion_times


SHORT_WEIGHT_OPTIONS = (4, 6, 8, 10, 12)
MEDIUM_WEIGHT_OPTIONS = (1, 2, 3, 4, 5)
LONG_WEIGHT = 1


def generate_wrr_candidates():
    candidates = []
    for short_weight in SHORT_WEIGHT_OPTIONS:
        for medium_weight in MEDIUM_WEIGHT_OPTIONS:
            if short_weight < medium_weight:
                continue
            candidates.append(
                {
                    "short": short_weight,
                    "medium": medium_weight,
                    "long": LONG_WEIGHT,
                }
            )
    return candidates


def format_weight_label(class_weights):
    return f"{class_weights['short']}:{class_weights['medium']}:{class_weights['long']}"


def _safe_ratio(candidate_value, baseline_value):
    if baseline_value <= 0:
        return 1.0 if candidate_value <= 0 else 1.0 + candidate_value
    return candidate_value / baseline_value


def compute_candidate_score(candidate_metrics, rr_metrics):
    short_mean_ratio = _safe_ratio(
        candidate_metrics["short_mean_s"],
        rr_metrics["short_mean_s"],
    )
    overall_mean_ratio = _safe_ratio(
        candidate_metrics["overall_mean_s"],
        rr_metrics["overall_mean_s"],
    )
    p90_ratio = _safe_ratio(
        candidate_metrics["p90_s"],
        rr_metrics["p90_s"],
    )
    unfinished_long_ratio = _safe_ratio(
        candidate_metrics["unfinished_long_count"],
        rr_metrics["unfinished_long_count"],
    )
    return (
        (0.40 * short_mean_ratio)
        + (0.25 * overall_mean_ratio)
        + (0.20 * p90_ratio)
        + (0.15 * unfinished_long_ratio)
    )


def rank_candidates(ranked_candidates, top_k):
    filtered = filter_ranked_candidates(ranked_candidates, top_k=None)
    filtered.sort(key=lambda item: (item["score"], item["max_unfinished_long_ratio"]))
    if top_k is None:
        return filtered
    return filtered[:top_k]


def filter_ranked_candidates(ranked_candidates, top_k):
    kept = [
        item
        for item in ranked_candidates
        if item["max_unfinished_long_ratio"] <= 1.5
    ]
    kept.sort(key=lambda item: (item["score"], item["max_unfinished_long_ratio"]))
    if top_k is None:
        return kept
    return kept[:top_k]


def build_final_policy_results(baseline_results, best_wrr_results):
    policy_order = {
        "rr": 0,
        "strict_priority": 1,
        "wrr_default": 2,
        "wrr_best": 3,
    }
    scenario_order = []
    by_scenario = {}

    for result in [*baseline_results, *best_wrr_results]:
        policy_name = result["policy_name"]
        if policy_name not in policy_order:
            continue
        scenario_key = (
            result.get("arrival_mode"),
            result.get("load"),
        )
        if scenario_key not in by_scenario:
            by_scenario[scenario_key] = {}
            scenario_order.append(scenario_key)
        if policy_name in by_scenario[scenario_key]:
            continue
        by_scenario[scenario_key][policy_name] = result

    final_results = []
    for scenario_key in scenario_order:
        scenario_results = by_scenario[scenario_key]
        for policy_name in policy_order:
            if policy_name in scenario_results:
                final_results.append(scenario_results[policy_name])
    return final_results


def _scenario_seed(config, arrival_index, load_index, repeat_index):
    return (
        config.random_seed
        + (arrival_index * 100_000)
        + (load_index * 10_000)
        + repeat_index
    )


def _clone_config_with_wrr_weights(config, class_weights):
    scenario_config = deepcopy(config)
    scenario_config.policies["wrr"].class_weights = dict(class_weights)
    return scenario_config


def _result_to_dict(result, arrival_mode, load, policy_name, seed):
    data = asdict(result)
    data["arrival_mode"] = arrival_mode
    data["load"] = load
    data["policy_name"] = policy_name
    data["repeat_count"] = 1
    data["seeds"] = [seed]
    return data


def _extract_candidate_metrics(result):
    summary = summarize_completion_times(result["completion_records"])
    short_summary = summary.by_class.get("short")
    return {
        "short_mean_s": (
            short_summary.mean_s
            if short_summary is not None
            else summary.overall_mean_s
        ),
        "overall_mean_s": summary.overall_mean_s,
        "p90_s": summary.p90_s,
        "unfinished_long_count": result["unfinished_by_class"].get("long", 0),
        "completed_long_count": result["completed_by_class"].get("long", 0),
    }


def _aggregate_policy_results(results):
    grouped = {}
    for result in results:
        key = (result["arrival_mode"], result["load"], result["policy_name"])
        bucket = grouped.setdefault(
            key,
            {
                "scenario_name": f"{result['arrival_mode']}-{result['load']:.2f}-{result['policy_name']}",
                "arrival_mode": result["arrival_mode"],
                "load": result["load"],
                "policy_name": result["policy_name"],
                "completion_records": [],
                "throughput_gbps": [],
                "utilization": [],
                "completed_by_class": {"short": [], "medium": [], "long": []},
                "unfinished_by_class": {"short": [], "medium": [], "long": []},
                "unfinished_request_count": [],
                "completed_request_count": [],
                "seeds": [],
            },
        )
        bucket["completion_records"].extend(result["completion_records"])
        bucket["throughput_gbps"].append(result["throughput_gbps"])
        bucket["utilization"].append(result["utilization"])
        bucket["unfinished_request_count"].append(result["unfinished_request_count"])
        bucket["completed_request_count"].append(result["completed_request_count"])
        bucket["seeds"].extend(result.get("seeds", []))
        for class_name in ("short", "medium", "long"):
            bucket["completed_by_class"][class_name].append(
                result["completed_by_class"].get(class_name, 0)
            )
            bucket["unfinished_by_class"][class_name].append(
                result["unfinished_by_class"].get(class_name, 0)
            )

    aggregated = []
    for bucket in grouped.values():
        aggregated.append(
            {
                "scenario_name": bucket["scenario_name"],
                "arrival_mode": bucket["arrival_mode"],
                "load": bucket["load"],
                "policy_name": bucket["policy_name"],
                "completion_records": bucket["completion_records"],
                "throughput_gbps": fmean(bucket["throughput_gbps"]),
                "utilization": fmean(bucket["utilization"]),
                "completed_by_class": {
                    class_name: fmean(values)
                    for class_name, values in bucket["completed_by_class"].items()
                },
                "unfinished_by_class": {
                    class_name: fmean(values)
                    for class_name, values in bucket["unfinished_by_class"].items()
                },
                "unfinished_request_count": fmean(bucket["unfinished_request_count"]),
                "completed_request_count": fmean(bucket["completed_request_count"]),
                "repeat_count": len(bucket["throughput_gbps"]),
                "seeds": bucket["seeds"],
            }
        )
    aggregated.sort(key=lambda item: (item["arrival_mode"], item["load"], item["policy_name"]))
    return aggregated


def _evaluate_candidate_space(config, candidates):
    candidate_buckets = {
        format_weight_label(candidate): {
            "weight_label": format_weight_label(candidate),
            "class_weights": dict(candidate),
            "score_values": [],
            "short_mean_s": [],
            "overall_mean_s": [],
            "p90_s": [],
            "completed_long_count": [],
            "unfinished_long_count": [],
            "max_unfinished_long_ratio": 0.0,
        }
        for candidate in candidates
    }

    for arrival_index, arrival_mode in enumerate(config.arrival_modes):
        repetition_count = config.repetitions_by_arrival.get(arrival_mode, 1)
        for load_index, load in enumerate(config.load_sweep):
            for repeat_index in range(repetition_count):
                scenario_seed = _scenario_seed(
                    config,
                    arrival_index=arrival_index,
                    load_index=load_index,
                    repeat_index=repeat_index,
                )
                workload = build_workload_template(
                    config=config,
                    arrival_mode=arrival_mode,
                    load=load,
                    duration_s=config.measurement_s,
                    warmup_s=config.warmup_s,
                    seed=scenario_seed,
                )
                rr_result = _result_to_dict(
                    run_single_scenario_from_workload(
                        scenario_name=f"{arrival_mode}-{load:.2f}-rr-run{repeat_index}",
                        policy_name="rr",
                        workload_template=workload,
                        duration_s=config.measurement_s,
                        warmup_s=config.warmup_s,
                        config=config,
                    ),
                    arrival_mode=arrival_mode,
                    load=load,
                    policy_name="rr",
                    seed=scenario_seed,
                )
                rr_metrics = _extract_candidate_metrics(rr_result)

                for candidate in candidates:
                    candidate_label = format_weight_label(candidate)
                    candidate_config = _clone_config_with_wrr_weights(config, candidate)
                    candidate_result = _result_to_dict(
                        run_single_scenario_from_workload(
                            scenario_name=f"{arrival_mode}-{load:.2f}-{candidate_label}-run{repeat_index}",
                            policy_name="wrr",
                            workload_template=workload,
                            duration_s=candidate_config.measurement_s,
                            warmup_s=candidate_config.warmup_s,
                            config=candidate_config,
                        ),
                        arrival_mode=arrival_mode,
                        load=load,
                        policy_name=candidate_label,
                        seed=scenario_seed,
                    )
                    candidate_metrics = _extract_candidate_metrics(candidate_result)
                    bucket = candidate_buckets[candidate_label]
                    bucket["score_values"].append(
                        compute_candidate_score(candidate_metrics, rr_metrics)
                    )
                    bucket["short_mean_s"].append(candidate_metrics["short_mean_s"])
                    bucket["overall_mean_s"].append(candidate_metrics["overall_mean_s"])
                    bucket["p90_s"].append(candidate_metrics["p90_s"])
                    bucket["completed_long_count"].append(
                        candidate_metrics["completed_long_count"]
                    )
                    bucket["unfinished_long_count"].append(
                        candidate_metrics["unfinished_long_count"]
                    )
                    bucket["max_unfinished_long_ratio"] = max(
                        bucket["max_unfinished_long_ratio"],
                        _safe_ratio(
                            candidate_metrics["unfinished_long_count"],
                            rr_metrics["unfinished_long_count"],
                        ),
                    )

    ranked_candidates = []
    for bucket in candidate_buckets.values():
        ranked_candidates.append(
            {
                "weight_label": bucket["weight_label"],
                "class_weights": bucket["class_weights"],
                "score": fmean(bucket["score_values"]),
                "short_mean_s": fmean(bucket["short_mean_s"]),
                "overall_mean_s": fmean(bucket["overall_mean_s"]),
                "p90_s": fmean(bucket["p90_s"]),
                "completed_long_count": fmean(bucket["completed_long_count"]),
                "unfinished_long_count": fmean(bucket["unfinished_long_count"]),
                "max_unfinished_long_ratio": bucket["max_unfinished_long_ratio"],
            }
        )
    ranked_candidates.sort(key=lambda item: (item["score"], item["max_unfinished_long_ratio"]))
    return ranked_candidates


def _run_final_comparison(config, best_candidate):
    scenario_results = []
    default_label = format_weight_label(config.policies["wrr"].class_weights)

    for arrival_index, arrival_mode in enumerate(config.arrival_modes):
        repetition_count = config.repetitions_by_arrival.get(arrival_mode, 1)
        for load_index, load in enumerate(config.load_sweep):
            for repeat_index in range(repetition_count):
                scenario_seed = _scenario_seed(
                    config,
                    arrival_index=arrival_index,
                    load_index=load_index,
                    repeat_index=repeat_index,
                )
                workload = build_workload_template(
                    config=config,
                    arrival_mode=arrival_mode,
                    load=load,
                    duration_s=config.measurement_s,
                    warmup_s=config.warmup_s,
                    seed=scenario_seed,
                )

                for actual_policy_name, report_policy_name, policy_config in (
                    ("rr", "rr", config),
                    ("strict_priority", "strict_priority", config),
                    ("wrr", "wrr_default", config),
                    (
                        "wrr",
                        "wrr_best",
                        _clone_config_with_wrr_weights(config, best_candidate["class_weights"]),
                    ),
                ):
                    scenario_results.append(
                        _result_to_dict(
                            run_single_scenario_from_workload(
                                scenario_name=f"{arrival_mode}-{load:.2f}-{report_policy_name}-run{repeat_index}",
                                policy_name=actual_policy_name,
                                workload_template=workload,
                                duration_s=policy_config.measurement_s,
                                warmup_s=policy_config.warmup_s,
                                config=policy_config,
                            ),
                            arrival_mode=arrival_mode,
                            load=load,
                            policy_name=report_policy_name,
                            seed=scenario_seed,
                        )
                    )

    final_results = _aggregate_policy_results(scenario_results)
    baseline_results = [
        result
        for result in final_results
        if result["policy_name"] in {"rr", "strict_priority", "wrr_default"}
    ]
    best_wrr_results = [
        result
        for result in final_results
        if result["policy_name"] == "wrr_best"
    ]
    return build_final_policy_results(baseline_results, best_wrr_results), default_label


def run_wrr_weight_search(coarse_config, fine_config):
    candidates = generate_wrr_candidates()
    coarse_ranked_candidates = _evaluate_candidate_space(coarse_config, candidates)
    top_candidates = rank_candidates(coarse_ranked_candidates, top_k=5)
    if not top_candidates:
        top_candidates = coarse_ranked_candidates[:1]
    best_candidate = top_candidates[0]
    final_results, default_weight_label = _run_final_comparison(
        fine_config,
        best_candidate,
    )
    return {
        "candidate_ranking": coarse_ranked_candidates,
        "top_candidates": top_candidates,
        "best_candidate": best_candidate,
        "default_weight_label": default_weight_label,
        "final_results": final_results,
        "report_metadata": {
            "mode": "wrr_search",
            "candidate_ranking": coarse_ranked_candidates,
            "best_candidate": best_candidate,
            "default_weight_label": default_weight_label,
            "coarse_settings": {
                "arrival_modes": list(coarse_config.arrival_modes),
                "load_sweep": list(coarse_config.load_sweep),
                "measurement_s": coarse_config.measurement_s,
                "time_step_us": coarse_config.time_step_us,
            },
            "fine_settings": {
                "arrival_modes": list(fine_config.arrival_modes),
                "load_sweep": list(fine_config.load_sweep),
                "measurement_s": fine_config.measurement_s,
                "time_step_us": fine_config.time_step_us,
            },
        },
    }
