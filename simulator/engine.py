from copy import deepcopy
import random
from collections import defaultdict
from statistics import fmean

from policies.mlfq_base import MlfqBasePolicy
from policies.mlfq_base_opt import MlfqBaseOptPolicy
from policies.mlfq_byte import MlfqBytePolicy
from policies.mlfq_byte_opt import MlfqByteOptPolicy
from policies.rr import RoundRobinPolicy
from policies.strict_priority import StrictPriorityPolicy
from policies.wrr import WeightedRoundRobinPolicy
from simulator.allocator import allocate_bandwidth, filter_highest_priority_flows
from simulator.config import (
    DEFAULT_CHUNK_SIZE_MB,
    DEFAULT_ENABLED_POLICIES,
    DEFAULT_LOAD_SWEEP,
    DEFAULT_MEASUREMENT_S,
    DEFAULT_MLFQ_BASE_OPT_AGING_THRESHOLD_MS,
    DEFAULT_MLFQ_BASE_OPT_BOOST_INTERVAL_MS,
    DEFAULT_MLFQ_BASE_OPT_LEVEL_QUANTA_MS,
    DEFAULT_MLFQ_BYTE_OPT_AGING_THRESHOLD_MS,
    DEFAULT_MLFQ_BYTE_OPT_BOOST_INTERVAL_MS,
    DEFAULT_MLFQ_BYTE_OPT_LEVEL_BUDGETS_MB,
    DEFAULT_MLFQ_OPT_CLASS_WEIGHTS,
    DEFAULT_RANDOM_SEED,
    DEFAULT_REPETITIONS_BY_ARRIVAL,
    DEFAULT_SSU_COUNT,
    DEFAULT_TIME_STEP_US,
    DEFAULT_WARMUP_S,
    MlfqBasePolicyConfig,
    MlfqBaseOptPolicyConfig,
    MlfqBytePolicyConfig,
    MlfqByteOptPolicyConfig,
    RequestClassConfig,
    SimulationConfig,
    WrrPolicyConfig,
)
from simulator.generator import build_arrival_schedule, sample_request_class
from simulator.metrics import summarize_completion_times
from simulator.models import BYTES_PER_MB, Request, RequestClass, ScenarioResult
from simulator.placement import build_request_flows


BITS_PER_GIGABIT = 1_000_000_000
EPSILON_BYTES = 1e-9


def _build_default_config() -> SimulationConfig:
    request_classes = {
        "short": RequestClassConfig(size_mb=80, ratio=0.60),
        "medium": RequestClassConfig(size_mb=320, ratio=0.35),
        "long": RequestClassConfig(size_mb=1280, ratio=0.05),
    }
    policies = {
        "wrr": WrrPolicyConfig(class_weights={"short": 10, "medium": 4, "long": 2}),
        "mlfq_base": MlfqBasePolicyConfig(
            level_count=8,
            service_quantum_ms=1.6,
            boost_interval_ms=25.6,
        ),
        "mlfq_byte": MlfqBytePolicyConfig(
            level_budgets_mb=[10, 20, 40, 80, 160, 320, 640],
            boost_interval_ms=25.6,
        ),
        "mlfq_base_opt": MlfqBaseOptPolicyConfig(
            level_quanta_ms=list(DEFAULT_MLFQ_BASE_OPT_LEVEL_QUANTA_MS),
            boost_interval_ms=DEFAULT_MLFQ_BASE_OPT_BOOST_INTERVAL_MS,
            aging_threshold_ms=DEFAULT_MLFQ_BASE_OPT_AGING_THRESHOLD_MS,
            same_level_class_weights=dict(DEFAULT_MLFQ_OPT_CLASS_WEIGHTS),
        ),
        "mlfq_byte_opt": MlfqByteOptPolicyConfig(
            level_budgets_mb=list(DEFAULT_MLFQ_BYTE_OPT_LEVEL_BUDGETS_MB),
            boost_interval_ms=DEFAULT_MLFQ_BYTE_OPT_BOOST_INTERVAL_MS,
            aging_threshold_ms=DEFAULT_MLFQ_BYTE_OPT_AGING_THRESHOLD_MS,
            same_level_class_weights=dict(DEFAULT_MLFQ_OPT_CLASS_WEIGHTS),
        ),
    }
    return SimulationConfig(
        global_bandwidth_gbps=400.0,
        per_ssu_bandwidth_gbps=50.0,
        chunk_size_mb=DEFAULT_CHUNK_SIZE_MB,
        ssu_count=DEFAULT_SSU_COUNT,
        request_classes=request_classes,
        policies=policies,
        arrival_modes=["poisson", "uniform"],
        load_sweep=DEFAULT_LOAD_SWEEP,
        enabled_policies=DEFAULT_ENABLED_POLICIES,
        warmup_s=DEFAULT_WARMUP_S,
        measurement_s=DEFAULT_MEASUREMENT_S,
        time_step_us=DEFAULT_TIME_STEP_US,
        random_seed=DEFAULT_RANDOM_SEED,
        repetitions_by_arrival=DEFAULT_REPETITIONS_BY_ARRIVAL,
    )


def _normalize_class_ratios(request_classes: dict[str, RequestClassConfig]) -> dict[str, float]:
    total_ratio = sum(request_class.ratio for request_class in request_classes.values())
    return {
        class_name: request_class.ratio / total_ratio
        for class_name, request_class in request_classes.items()
    }


def _build_request_class_models(
    request_classes: dict[str, RequestClassConfig],
) -> dict[str, RequestClass]:
    return {
        class_name: RequestClass(
            name=class_name,
            size_mb=request_class.size_mb,
            ratio=request_class.ratio,
        )
        for class_name, request_class in request_classes.items()
    }


def _mean_request_bytes(request_classes: dict[str, RequestClassConfig]) -> float:
    class_ratios = _normalize_class_ratios(request_classes)
    return sum(
        request_classes[class_name].size_mb * BYTES_PER_MB * class_ratio
        for class_name, class_ratio in class_ratios.items()
    )


def _gbps_to_bytes(gbps: float, duration_s: float) -> float:
    return gbps * BITS_PER_GIGABIT * duration_s / 8.0


def _build_requests_for_scenario(
    config: SimulationConfig,
    arrival_mode: str,
    load: float,
    duration_s: float,
    warmup_s: float,
    seed: int,
):
    class_ratios = _normalize_class_ratios(config.request_classes)
    request_class_models = _build_request_class_models(config.request_classes)
    average_request_bytes = _mean_request_bytes(config.request_classes)
    service_bytes_per_s = _gbps_to_bytes(config.global_bandwidth_gbps, 1.0)
    request_rate_qps = (load * service_bytes_per_s) / average_request_bytes
    total_run_s = warmup_s + duration_s
    arrivals = build_arrival_schedule(
        arrival_mode=arrival_mode,
        request_rate_qps=request_rate_qps,
        duration_s=total_run_s,
        seed=seed,
    )

    request_rng = random.Random(seed)
    requests = []
    flows_by_key = {}
    for request_id, arrival_time_s in enumerate(arrivals, start=1):
        request_class_name = sample_request_class(class_ratios, request_rng)
        request = Request.create(
            request_id=request_id,
            request_class=request_class_models[request_class_name],
            arrival_time_s=arrival_time_s,
        )
        flows = build_request_flows(
            request=request,
            chunk_size_mb=config.chunk_size_mb,
            ssu_count=config.ssu_count,
            placement_seed=seed,
        )
        request.flow_ids = [(flow.request_id, flow.ssu_id) for flow in flows]
        requests.append(request)
        for flow in flows:
            flows_by_key[(flow.request_id, flow.ssu_id)] = flow
    return requests, flows_by_key


def build_workload_template(
    config: SimulationConfig,
    arrival_mode: str,
    load: float,
    duration_s: float,
    warmup_s: float,
    seed: int,
):
    requests, flows_by_key = _build_requests_for_scenario(
        config=config,
        arrival_mode=arrival_mode,
        load=load,
        duration_s=duration_s,
        warmup_s=warmup_s,
        seed=seed,
    )
    return {
        "arrival_mode": arrival_mode,
        "load": load,
        "seed": seed,
        "requests": requests,
        "flows_by_key": flows_by_key,
    }


def _instantiate_policy(policy_name: str, config: SimulationConfig):
    if policy_name == "rr":
        return RoundRobinPolicy()
    if policy_name == "strict_priority":
        return StrictPriorityPolicy()
    if policy_name == "wrr":
        return WeightedRoundRobinPolicy(config.policies["wrr"].class_weights)
    if policy_name == "mlfq_base":
        policy_config = config.policies["mlfq_base"]
        return MlfqBasePolicy(
            level_count=policy_config.level_count,
            service_quantum_s=policy_config.service_quantum_ms / 1000.0,
            boost_interval_s=policy_config.boost_interval_ms / 1000.0,
        )
    if policy_name == "mlfq_byte":
        policy_config = config.policies["mlfq_byte"]
        return MlfqBytePolicy(
            level_budgets_mb=policy_config.level_budgets_mb,
            boost_interval_s=policy_config.boost_interval_ms / 1000.0,
        )
    if policy_name == "mlfq_base_opt":
        policy_config = config.policies["mlfq_base_opt"]
        return MlfqBaseOptPolicy(
            level_quanta_s=[value / 1000.0 for value in policy_config.level_quanta_ms],
            boost_interval_s=policy_config.boost_interval_ms / 1000.0,
            aging_threshold_s=policy_config.aging_threshold_ms / 1000.0,
            same_level_class_weights=policy_config.same_level_class_weights,
        )
    if policy_name == "mlfq_byte_opt":
        policy_config = config.policies["mlfq_byte_opt"]
        return MlfqByteOptPolicy(
            level_budgets_mb=policy_config.level_budgets_mb,
            boost_interval_s=policy_config.boost_interval_ms / 1000.0,
            aging_threshold_s=policy_config.aging_threshold_ms / 1000.0,
            same_level_class_weights=policy_config.same_level_class_weights,
        )
    raise ValueError(f"Unsupported policy: {policy_name}")


def _build_active_flow_views(active_flow_keys, flows_by_key, requests_by_id):
    active_flows = []
    for flow_key in sorted(active_flow_keys):
        flow = flows_by_key[flow_key]
        if flow.remaining_bytes <= EPSILON_BYTES:
            continue
        request = requests_by_id[flow.request_id]
        active_flows.append(
            {
                "key": flow_key,
                "request_id": flow.request_id,
                "request_class": request.request_class.name,
                "ssu_id": flow.ssu_id,
            }
        )
    return active_flows


def _build_policy_decision(policy_name, policy, active_flows, request_states):
    if policy_name in {"mlfq_base", "mlfq_byte", "mlfq_base_opt", "mlfq_byte_opt"}:
        return policy.build_decision(active_flows, request_states)
    return policy.build_decision(active_flows)


def _build_allocatable_flows(active_flows, decision):
    if decision.priorities:
        prioritized_flows = [
            {
                "key": flow["key"],
                "request_id": flow["request_id"],
                "ssu_id": flow["ssu_id"],
                "priority": decision.priorities[flow["key"]],
                "weight": decision.weights.get(flow["key"], 1.0),
            }
            for flow in active_flows
        ]
        eligible = filter_highest_priority_flows(prioritized_flows)
        return [
            {
                "key": flow["key"],
                "ssu_id": flow["ssu_id"],
                "weight": flow["weight"],
            }
            for flow in eligible
        ]

    return [
        {
            "key": flow["key"],
            "ssu_id": flow["ssu_id"],
            "weight": decision.weights.get(flow["key"], 1.0),
        }
        for flow in active_flows
    ]


def _update_policy_state(policy_name, policy, request_states, served_by_request_bytes, time_step_s, now_s):
    if policy_name in {"mlfq_base", "mlfq_base_opt"}:
        for request_id in served_by_request_bytes:
            policy.record_service(
                request_states[request_id],
                served_time_s=time_step_s,
                now_s=now_s,
            )
    elif policy_name in {"mlfq_byte", "mlfq_byte_opt"}:
        for request_id, served_bytes in served_by_request_bytes.items():
            policy.record_service(
                request_states[request_id],
                served_bytes=served_bytes,
                now_s=now_s,
            )


def _initialize_request_state(policy_name, policy, request_id, now_s):
    if policy_name in {"mlfq_base_opt", "mlfq_byte_opt"}:
        return policy.initialize_request_state(request_id, now_s=now_s)
    if policy_name in {"mlfq_base", "mlfq_byte"}:
        return policy.initialize_request_state(request_id)
    return None


def _prepare_mlfq_policy(policy_name, policy, request_states, now_s):
    if not request_states:
        return
    if policy_name in {"mlfq_base", "mlfq_byte"}:
        policy.maybe_boost(list(request_states.values()), now_s)
        return
    if policy_name in {"mlfq_base_opt", "mlfq_byte_opt"}:
        policy.maybe_boost(list(request_states.values()), now_s)
        policy.maybe_promote_waiting(request_states, now_s)


def _request_has_active_flows(request, active_flow_keys):
    return any(flow_key in active_flow_keys for flow_key in request.flow_ids)


def _count_unfinished_requests(requests, active_flow_keys, measurement_end_s):
    unfinished_by_class = {"short": 0, "medium": 0, "long": 0}
    unfinished_request_count = 0
    for request in requests:
        if request.arrival_time_s >= measurement_end_s:
            continue
        if not _request_has_active_flows(request, active_flow_keys):
            continue
        unfinished_request_count += 1
        unfinished_by_class[request.request_class.name] += 1
    return unfinished_request_count, unfinished_by_class


def _count_completed_requests_by_class(completion_records):
    completed_by_class = {"short": 0, "medium": 0, "long": 0}
    for record in completion_records:
        completed_by_class[record["request_class"]] += 1
    return completed_by_class


def _run_single_scenario_from_state(
    scenario_name,
    policy_name,
    requests,
    flows_by_key,
    duration_s,
    warmup_s,
    scenario_config: SimulationConfig,
):
    requests_by_id = {request.request_id: request for request in requests}
    policy = _instantiate_policy(policy_name, scenario_config)
    request_states = {}
    completion_records = []
    active_request_ids = set()
    active_flow_keys = set()
    arrival_index = 0
    measured_transmitted_bytes = 0.0
    measurement_end_s = warmup_s + duration_s
    time_step_s = scenario_config.time_step_us / 1_000_000.0
    total_steps = int(round(measurement_end_s / time_step_s))

    for step_index in range(total_steps):
        now_s = step_index * time_step_s
        while arrival_index < len(requests):
            request = requests[arrival_index]
            if request.arrival_time_s > now_s + 1e-15:
                break
            request.start_time_s = now_s
            active_request_ids.add(request.request_id)
            active_flow_keys.update(request.flow_ids)
            request_state = _initialize_request_state(
                policy_name=policy_name,
                policy=policy,
                request_id=request.request_id,
                now_s=now_s,
            )
            if request_state is not None:
                request_states[request.request_id] = request_state
            arrival_index += 1

        _prepare_mlfq_policy(
            policy_name=policy_name,
            policy=policy,
            request_states=request_states,
            now_s=now_s,
        )

        active_flows = _build_active_flow_views(
            active_flow_keys=active_flow_keys,
            flows_by_key=flows_by_key,
            requests_by_id=requests_by_id,
        )
        if active_flows:
            decision = _build_policy_decision(
                policy_name=policy_name,
                policy=policy,
                active_flows=active_flows,
                request_states=request_states,
            )
            allocatable_flows = _build_allocatable_flows(active_flows, decision)
            allocations = allocate_bandwidth(
                flows=allocatable_flows,
                global_cap_gbps=scenario_config.global_bandwidth_gbps,
                per_ssu_cap_gbps=scenario_config.per_ssu_bandwidth_gbps,
            )

            served_by_request_bytes = defaultdict(float)
            for flow_key, allocation_gbps in allocations.items():
                if allocation_gbps <= 0:
                    continue
                flow = flows_by_key[flow_key]
                request = requests_by_id[flow.request_id]
                transmitted_bytes = min(
                    flow.remaining_bytes,
                    _gbps_to_bytes(allocation_gbps, time_step_s),
                )
                if transmitted_bytes <= EPSILON_BYTES:
                    continue
                flow.remaining_bytes = max(0.0, flow.remaining_bytes - transmitted_bytes)
                flow.served_bytes += transmitted_bytes
                request.remaining_bytes = max(
                    0.0,
                    request.remaining_bytes - transmitted_bytes,
                )
                served_by_request_bytes[flow.request_id] += transmitted_bytes
                if warmup_s <= now_s < measurement_end_s:
                    measured_transmitted_bytes += transmitted_bytes

            _update_policy_state(
                policy_name=policy_name,
                policy=policy,
                request_states=request_states,
                served_by_request_bytes=served_by_request_bytes,
                time_step_s=time_step_s,
                now_s=now_s + time_step_s,
            )

        finished_flow_keys = [
            flow_key
            for flow_key in active_flow_keys
            if flows_by_key[flow_key].remaining_bytes <= EPSILON_BYTES
        ]
        for flow_key in finished_flow_keys:
            active_flow_keys.remove(flow_key)

        completed_request_ids = []
        for request_id in active_request_ids:
            request = requests_by_id[request_id]
            if _request_has_active_flows(request, active_flow_keys):
                continue
            request.remaining_bytes = 0.0
            request.completion_time_s = now_s + time_step_s
            completed_request_ids.append(request_id)
            if warmup_s <= request.completion_time_s < measurement_end_s + 1e-15:
                completion_records.append(
                    {
                        "request_class": request.request_class.name,
                        "completion_time_s": request.completion_time_s
                        - request.arrival_time_s,
                    }
                )

        for request_id in completed_request_ids:
            active_request_ids.remove(request_id)
            request_states.pop(request_id, None)

    summary = summarize_completion_times(completion_records)
    completed_by_class = _count_completed_requests_by_class(completion_records)
    unfinished_request_count, unfinished_by_class = _count_unfinished_requests(
        requests=requests,
        active_flow_keys=active_flow_keys,
        measurement_end_s=measurement_end_s,
    )
    throughput_gbps = (
        measured_transmitted_bytes * 8.0 / duration_s / BITS_PER_GIGABIT
        if duration_s > 0
        else 0.0
    )
    utilization = (
        throughput_gbps / scenario_config.global_bandwidth_gbps
        if scenario_config.global_bandwidth_gbps > 0
        else 0.0
    )
    return ScenarioResult(
        scenario_name=scenario_name,
        completed_request_count=len(completion_records),
        mean_completion_time_s=summary.overall_mean_s,
        throughput_gbps=throughput_gbps,
        utilization=utilization,
        completed_by_class=completed_by_class,
        unfinished_request_count=unfinished_request_count,
        unfinished_by_class=unfinished_by_class,
        completion_records=completion_records,
    )


def run_single_scenario(
    scenario_name,
    arrival_mode,
    load,
    policy_name,
    duration_s,
    warmup_s,
    seed,
    config: SimulationConfig | None = None,
):
    scenario_config = config or _build_default_config()
    workload_template = build_workload_template(
        config=scenario_config,
        arrival_mode=arrival_mode,
        load=load,
        duration_s=duration_s,
        warmup_s=warmup_s,
        seed=seed,
    )
    return run_single_scenario_from_workload(
        scenario_name=scenario_name,
        policy_name=policy_name,
        workload_template=workload_template,
        duration_s=duration_s,
        warmup_s=warmup_s,
        config=scenario_config,
    )


def run_single_scenario_from_workload(
    scenario_name,
    policy_name,
    workload_template,
    duration_s,
    warmup_s,
    config: SimulationConfig | None = None,
):
    scenario_config = config or _build_default_config()
    return _run_single_scenario_from_state(
        scenario_name=scenario_name,
        policy_name=policy_name,
        requests=deepcopy(workload_template["requests"]),
        flows_by_key=deepcopy(workload_template["flows_by_key"]),
        duration_s=duration_s,
        warmup_s=warmup_s,
        scenario_config=scenario_config,
    )


def run_experiment_matrix(config):
    results = []
    for arrival_index, arrival_mode in enumerate(config.arrival_modes):
        repetition_count = config.repetitions_by_arrival.get(arrival_mode, 1)
        for load_index, load in enumerate(config.load_sweep):
            for policy_name in config.enabled_policies:
                repeated_results = []
                seeds = []
                for repeat_index in range(repetition_count):
                    scenario_seed = (
                        config.random_seed
                        + (arrival_index * 100_000)
                        + (load_index * 10_000)
                        + repeat_index
                    )
                    seeds.append(scenario_seed)
                    repeated_results.append(
                        run_single_scenario(
                            scenario_name=f"{arrival_mode}-{load:.2f}-{policy_name}-run{repeat_index}",
                            arrival_mode=arrival_mode,
                            load=load,
                            policy_name=policy_name,
                            duration_s=config.measurement_s,
                            warmup_s=config.warmup_s,
                            seed=scenario_seed,
                            config=config,
                        )
                    )

                combined_records = []
                for repeated_result in repeated_results:
                    combined_records.extend(repeated_result.completion_records)
                summary = summarize_completion_times(combined_records)
                results.append(
                    {
                        "scenario_name": f"{arrival_mode}-{load:.2f}-{policy_name}",
                        "arrival_mode": arrival_mode,
                        "load": load,
                        "policy_name": policy_name,
                        "mean_completion_time_s": summary.overall_mean_s,
                        "throughput_gbps": fmean(
                            result.throughput_gbps for result in repeated_results
                        ),
                        "utilization": fmean(
                            result.utilization for result in repeated_results
                        ),
                        "completed_request_count": sum(
                            result.completed_request_count for result in repeated_results
                        ),
                        "completed_by_class": {
                            class_name: fmean(
                                result.completed_by_class.get(class_name, 0)
                                for result in repeated_results
                            )
                            for class_name in ("short", "medium", "long")
                        },
                        "unfinished_request_count": fmean(
                            result.unfinished_request_count
                            for result in repeated_results
                        ),
                        "unfinished_by_class": {
                            class_name: fmean(
                                result.unfinished_by_class.get(class_name, 0)
                                for result in repeated_results
                            )
                            for class_name in ("short", "medium", "long")
                        },
                        "repeat_count": repetition_count,
                        "seeds": seeds,
                        "completion_records": combined_records,
                    }
                )
    return results
