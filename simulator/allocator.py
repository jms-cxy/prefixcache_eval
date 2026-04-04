from collections import defaultdict


def allocate_bandwidth(flows, global_cap_gbps: float, per_ssu_cap_gbps: float):
    allocations = {}
    total_weight = sum(flow["weight"] for flow in flows) or 1.0
    provisional = {
        flow["key"]: global_cap_gbps * (flow["weight"] / total_weight)
        for flow in flows
    }
    per_ssu_groups = defaultdict(list)
    for flow in flows:
        per_ssu_groups[flow["ssu_id"]].append(flow)
    for ssu_id, group in per_ssu_groups.items():
        ssu_total = sum(provisional[flow["key"]] for flow in group)
        scale = min(1.0, per_ssu_cap_gbps / ssu_total) if ssu_total else 1.0
        for flow in group:
            allocations[flow["key"]] = provisional[flow["key"]] * scale
    return allocations


def filter_highest_priority_flows(flows):
    highest = max(flow["priority"] for flow in flows)
    return [flow for flow in flows if flow["priority"] == highest]
