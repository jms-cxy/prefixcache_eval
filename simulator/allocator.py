from collections import defaultdict


def allocate_bandwidth(flows, global_cap_gbps: float, per_ssu_cap_gbps: float):
    allocations = {flow["key"]: 0.0 for flow in flows}
    pending_flows = list(flows)
    remaining_global_gbps = float(global_cap_gbps)
    remaining_ssu_gbps = defaultdict(lambda: float(per_ssu_cap_gbps))
    epsilon = 1e-12

    while pending_flows and remaining_global_gbps > epsilon:
        total_weight = sum(flow["weight"] for flow in pending_flows)
        if total_weight <= epsilon:
            provisional = {
                flow["key"]: remaining_global_gbps / len(pending_flows)
                for flow in pending_flows
            }
        else:
            provisional = {
                flow["key"]: remaining_global_gbps * (flow["weight"] / total_weight)
                for flow in pending_flows
            }

        per_ssu_groups = defaultdict(list)
        for flow in pending_flows:
            per_ssu_groups[flow["ssu_id"]].append(flow)

        saturated_ssus = []
        for ssu_id, group in per_ssu_groups.items():
            group_total = sum(provisional[flow["key"]] for flow in group)
            if group_total > remaining_ssu_gbps[ssu_id] + epsilon:
                saturated_ssus.append(ssu_id)

        if not saturated_ssus:
            for flow in pending_flows:
                allocations[flow["key"]] += provisional[flow["key"]]
            break

        saturated_ssu_set = set(saturated_ssus)
        next_pending = []
        for ssu_id, group in per_ssu_groups.items():
            if ssu_id not in saturated_ssu_set:
                next_pending.extend(group)
                continue

            group_total = sum(provisional[flow["key"]] for flow in group)
            scale = remaining_ssu_gbps[ssu_id] / group_total if group_total > epsilon else 0.0
            allocated_total = 0.0
            for flow in group:
                allocation = provisional[flow["key"]] * scale
                allocations[flow["key"]] += allocation
                allocated_total += allocation
            remaining_global_gbps -= allocated_total
            remaining_ssu_gbps[ssu_id] = max(
                0.0,
                remaining_ssu_gbps[ssu_id] - allocated_total,
            )

        pending_flows = next_pending

    return allocations


def filter_highest_priority_flows(flows):
    highest = max(flow["priority"] for flow in flows)
    return [flow for flow in flows if flow["priority"] == highest]
