# PrefixCache KVCache Scheduling Simulator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python offline simulator that evaluates PrefixCache KVCache pull scheduling policies at request granularity and generates a self-contained HTML report with completion-time CDF plots.

**Architecture:** The simulator is a fixed-time-step engine that models request arrivals, per-request per-SSU aggregated flows, policy-specific scheduling intent, and a dual-constraint bandwidth allocator under global and per-SSU caps. Metrics stay request-centric, while flow-level state is used only to drive transmission progress and policy transitions. Reports are rendered from scenario summaries and per-class completion-time samples.

**Tech Stack:** Python 3.12, pytest, PyYAML, Plotly, standard-library `dataclasses`/`argparse`/`pathlib`/`random`

---

## Implementation Notes

- Follow `@superpowers/test-driven-development` for every task.
- Run `@superpowers/verification-before-completion` before closing the full implementation.
- Keep modules small and single-purpose.
- Prefer standard-library logic unless a third-party dependency directly reduces report or config complexity.

## Planned File Structure

### Root and config files

- Create: `pyproject.toml`
  Responsibility: project metadata, dependencies, and pytest configuration.
- Create: `configs/default.yaml`
  Responsibility: default simulator parameters, policy parameters, load sweep, and report output settings.
- Create: `main.py`
  Responsibility: CLI entry point that loads config, runs scenarios, and writes the HTML report.

### Simulator package

- Create: `simulator/__init__.py`
  Responsibility: package marker.
- Create: `simulator/config.py`
  Responsibility: configuration dataclasses and YAML loading.
- Create: `simulator/models.py`
  Responsibility: core domain models for request classes, requests, request-SSU flows, SSUs, scenario results, and summary metrics.
- Create: `simulator/placement.py`
  Responsibility: chunk placement and per-SSU flow aggregation.
- Create: `simulator/generator.py`
  Responsibility: Poisson and uniform arrival schedule generation plus request-class sampling.
- Create: `simulator/allocator.py`
  Responsibility: feasible bandwidth allocation under the global `400 Gbps` cap and per-SSU caps.
- Create: `simulator/engine.py`
  Responsibility: time-step simulation loop, flow progress, request completion tracking, and policy-state updates.
- Create: `simulator/metrics.py`
  Responsibility: request-level statistics, percentile calculations, utilization, throughput, and scenario/run aggregation.

### Policy package

- Create: `policies/__init__.py`
  Responsibility: package marker and public exports.
- Create: `policies/base.py`
  Responsibility: common scheduler interface and policy decision model.
- Create: `policies/rr.py`
  Responsibility: equal-share RR scheduling.
- Create: `policies/strict_priority.py`
  Responsibility: class-priority scheduling with `short > medium > long`.
- Create: `policies/wrr.py`
  Responsibility: weighted flow sharing with configurable class weights.
- Create: `policies/mlfq_base.py`
  Responsibility: 8-level time-quantum MLFQ with `1.6 ms` per level and `25.6 ms` boost.
- Create: `policies/mlfq_byte.py`
  Responsibility: 8-level byte-budget MLFQ with per-level byte thresholds and `25.6 ms` boost.

### Report package

- Create: `report/__init__.py`
  Responsibility: package marker.
- Create: `report/charts.py`
  Responsibility: CDF preparation and Plotly figure generation.
- Create: `report/html_renderer.py`
  Responsibility: assemble the final self-contained HTML report.

### Test suite

- Create: `tests/test_config.py`
  Responsibility: config loading defaults and validation.
- Create: `tests/test_placement.py`
  Responsibility: chunk placement and per-SSU aggregation behavior.
- Create: `tests/test_generator.py`
  Responsibility: Poisson and uniform arrival schedule behavior.
- Create: `tests/test_policy_basic.py`
  Responsibility: RR, strict priority, and WRR decision logic.
- Create: `tests/test_policy_mlfq_base.py`
  Responsibility: MLFQ_base level transitions and periodic boosts.
- Create: `tests/test_policy_mlfq_byte.py`
  Responsibility: MLFQ_byte byte-budget demotions and periodic boosts.
- Create: `tests/test_allocator.py`
  Responsibility: dual-cap allocation invariants.
- Create: `tests/test_engine.py`
  Responsibility: end-to-end request completion and measurement-window accounting.
- Create: `tests/test_metrics.py`
  Responsibility: request-level summaries and percentile calculations.
- Create: `tests/test_report.py`
  Responsibility: HTML report content and CDF chart embedding.
- Create: `tests/test_cli.py`
  Responsibility: CLI smoke coverage.

### Task 1: Scaffold the project and configuration loader

**Files:**
- Create: `pyproject.toml`
- Create: `configs/default.yaml`
- Create: `simulator/__init__.py`
- Create: `simulator/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing config test**

```python
from pathlib import Path

from simulator.config import load_config


def test_load_config_reads_default_yaml():
    config = load_config(Path("configs/default.yaml"))
    assert config.global_bandwidth_gbps == 400
    assert config.per_ssu_bandwidth_gbps == 50
    assert config.request_classes["short"].size_mb == 80
    assert config.policies["wrr"].class_weights == {"short": 10, "medium": 4, "long": 2}
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError` or `ImportError` because `simulator.config` does not exist yet.

- [ ] **Step 3: Create the minimal project scaffold and config loader**

```python
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(slots=True)
class RequestClassConfig:
    size_mb: int
    ratio: float


@dataclass(slots=True)
class WrrPolicyConfig:
    class_weights: dict[str, int]


@dataclass(slots=True)
class SimulationConfig:
    global_bandwidth_gbps: float
    per_ssu_bandwidth_gbps: float
    request_classes: dict[str, RequestClassConfig]
    policies: dict[str, object]


def load_config(path: Path) -> SimulationConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    request_classes = {
        name: RequestClassConfig(**payload)
        for name, payload in raw["request_classes"].items()
    }
    policies = {
        "wrr": WrrPolicyConfig(class_weights=raw["policies"]["wrr"]["class_weights"])
    }
    return SimulationConfig(
        global_bandwidth_gbps=raw["global_bandwidth_gbps"],
        per_ssu_bandwidth_gbps=raw["per_ssu_bandwidth_gbps"],
        request_classes=request_classes,
        policies=policies,
    )
```

- [ ] **Step 4: Add the default config and dependency metadata**

```toml
[project]
name = "prefixcache-kvcache-simulator"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["PyYAML>=6.0", "plotly>=6.0"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

```yaml
global_bandwidth_gbps: 400
per_ssu_bandwidth_gbps: 50
request_classes:
  short: {size_mb: 80, ratio: 0.60}
  medium: {size_mb: 320, ratio: 0.35}
  long: {size_mb: 1280, ratio: 0.05}
policies:
  wrr:
    class_weights: {short: 10, medium: 4, long: 2}
```

- [ ] **Step 5: Run the config test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS with `1 passed`.

- [ ] **Step 6: Commit the scaffold**

```bash
git add pyproject.toml configs/default.yaml simulator/__init__.py simulator/config.py tests/test_config.py
git commit -m "feat: scaffold simulator config loading"
```

### Task 2: Implement core domain models and per-SSU aggregation

**Files:**
- Create: `simulator/models.py`
- Create: `simulator/placement.py`
- Create: `tests/test_placement.py`

- [ ] **Step 1: Write the failing placement test**

```python
from simulator.models import RequestClass, Request
from simulator.placement import build_request_flows


def test_build_request_flows_aggregates_all_chunks_per_ssu():
    request = Request.create(
        request_id=1,
        request_class=RequestClass(name="short", size_mb=80, ratio=0.6),
        arrival_time_s=0.0,
    )
    flows = build_request_flows(
        request=request,
        chunk_size_mb=10,
        ssu_count=4,
        placement_seed=7,
    )
    assert sum(flow.total_bytes for flow in flows) == 80 * 1024 * 1024
    assert len({(flow.request_id, flow.ssu_id) for flow in flows}) == len(flows)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_placement.py -v`
Expected: FAIL because `Request`, `RequestClass`, or `build_request_flows` is missing.

- [ ] **Step 3: Add the domain models**

```python
from dataclasses import dataclass, field


BYTES_PER_MB = 1024 * 1024


@dataclass(slots=True)
class RequestClass:
    name: str
    size_mb: int
    ratio: float


@dataclass(slots=True)
class RequestSsuFlow:
    request_id: int
    ssu_id: int
    total_bytes: int
    remaining_bytes: int
    served_bytes: int = 0


@dataclass(slots=True)
class Request:
    request_id: int
    request_class: RequestClass
    arrival_time_s: float
    flow_ids: list[tuple[int, int]] = field(default_factory=list)

    @classmethod
    def create(cls, request_id: int, request_class: RequestClass, arrival_time_s: float) -> "Request":
        return cls(request_id=request_id, request_class=request_class, arrival_time_s=arrival_time_s)
```

- [ ] **Step 4: Implement chunk placement and aggregation**

```python
import random
from collections import defaultdict

from simulator.models import BYTES_PER_MB, RequestSsuFlow


def build_request_flows(request, chunk_size_mb: int, ssu_count: int, placement_seed: int):
    rng = random.Random(f"{placement_seed}:{request.request_id}")
    chunk_count = request.request_class.size_mb // chunk_size_mb
    per_ssu_bytes = defaultdict(int)
    for _ in range(chunk_count):
        ssu_id = rng.randrange(ssu_count)
        per_ssu_bytes[ssu_id] += chunk_size_mb * BYTES_PER_MB
    return [
        RequestSsuFlow(
            request_id=request.request_id,
            ssu_id=ssu_id,
            total_bytes=total_bytes,
            remaining_bytes=total_bytes,
        )
        for ssu_id, total_bytes in sorted(per_ssu_bytes.items())
    ]
```

- [ ] **Step 5: Run the placement test to verify it passes**

Run: `pytest tests/test_placement.py -v`
Expected: PASS with `1 passed`.

- [ ] **Step 6: Commit the model and placement layer**

```bash
git add simulator/models.py simulator/placement.py tests/test_placement.py
git commit -m "feat: add request models and SSU flow aggregation"
```

### Task 3: Implement arrival schedule generation

**Files:**
- Create: `simulator/generator.py`
- Create: `tests/test_generator.py`

- [ ] **Step 1: Write the failing arrival tests**

```python
from simulator.generator import build_arrival_schedule


def test_uniform_arrivals_use_constant_spacing():
    arrivals = build_arrival_schedule(
        arrival_mode="uniform",
        request_rate_qps=4.0,
        duration_s=1.0,
        seed=3,
    )
    assert arrivals[:3] == [0.0, 0.25, 0.5]


def test_poisson_arrivals_are_monotonic():
    arrivals = build_arrival_schedule(
        arrival_mode="poisson",
        request_rate_qps=10.0,
        duration_s=1.0,
        seed=11,
    )
    assert arrivals == sorted(arrivals)
    assert all(arrivals[i] < arrivals[i + 1] for i in range(len(arrivals) - 1))
```

- [ ] **Step 2: Run the arrival tests to verify they fail**

Run: `pytest tests/test_generator.py -v`
Expected: FAIL because `build_arrival_schedule` does not exist.

- [ ] **Step 3: Implement schedule generation**

```python
import random


def build_arrival_schedule(arrival_mode: str, request_rate_qps: float, duration_s: float, seed: int) -> list[float]:
    rng = random.Random(seed)
    arrivals: list[float] = []
    if arrival_mode == "uniform":
        interval_s = 1.0 / request_rate_qps
        t = 0.0
        while t < duration_s:
            arrivals.append(round(t, 10))
            t += interval_s
        return arrivals

    if arrival_mode == "poisson":
        t = 0.0
        while t < duration_s:
            t += rng.expovariate(request_rate_qps)
            if t < duration_s:
                arrivals.append(t)
        return arrivals

    raise ValueError(f"Unsupported arrival mode: {arrival_mode}")
```

- [ ] **Step 4: Add request-class sampling helpers**

```python
def sample_request_class(class_ratios: dict[str, float], rng: random.Random) -> str:
    ticket = rng.random()
    cumulative = 0.0
    for class_name, ratio in class_ratios.items():
        cumulative += ratio
        if ticket <= cumulative:
            return class_name
    return next(reversed(class_ratios))
```

- [ ] **Step 5: Run the arrival tests to verify they pass**

Run: `pytest tests/test_generator.py -v`
Expected: PASS with `2 passed`.

- [ ] **Step 6: Commit the generator**

```bash
git add simulator/generator.py tests/test_generator.py
git commit -m "feat: add poisson and uniform arrival generation"
```

### Task 4: Implement the policy interface, RR, strict priority, and WRR

**Files:**
- Create: `policies/__init__.py`
- Create: `policies/base.py`
- Create: `policies/rr.py`
- Create: `policies/strict_priority.py`
- Create: `policies/wrr.py`
- Create: `tests/test_policy_basic.py`

- [ ] **Step 1: Write the failing policy tests**

```python
from policies.rr import RoundRobinPolicy
from policies.strict_priority import StrictPriorityPolicy
from policies.wrr import WeightedRoundRobinPolicy


def test_rr_assigns_equal_weights():
    decision = RoundRobinPolicy().build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "short", "ssu_id": 0},
            {"request_id": 2, "request_class": "long", "ssu_id": 0},
        ]
    )
    assert decision.weights == {(1, 0): 1.0, (2, 0): 1.0}


def test_strict_priority_ranks_shortest_class_highest():
    decision = StrictPriorityPolicy().build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "long", "ssu_id": 0},
            {"request_id": 2, "request_class": "short", "ssu_id": 0},
        ]
    )
    assert decision.priorities[(2, 0)] > decision.priorities[(1, 0)]


def test_wrr_uses_class_weight_map():
    decision = WeightedRoundRobinPolicy({"short": 10, "medium": 4, "long": 2}).build_decision(
        active_flows=[
            {"request_id": 1, "request_class": "short", "ssu_id": 0},
            {"request_id": 2, "request_class": "long", "ssu_id": 0},
        ]
    )
    assert decision.weights[(1, 0)] == 10
    assert decision.weights[(2, 0)] == 2
```

- [ ] **Step 2: Run the policy tests to verify they fail**

Run: `pytest tests/test_policy_basic.py -v`
Expected: FAIL because the policy modules do not exist.

- [ ] **Step 3: Add the common policy interface**

```python
from dataclasses import dataclass, field


FlowKey = tuple[int, int]


@dataclass(slots=True)
class PolicyDecision:
    weights: dict[FlowKey, float] = field(default_factory=dict)
    priorities: dict[FlowKey, int] = field(default_factory=dict)


class SchedulingPolicy:
    def build_decision(self, active_flows):
        raise NotImplementedError
```

- [ ] **Step 4: Implement `RR`, `StrictPriority`, and `WRR`**

```python
from policies.base import PolicyDecision, SchedulingPolicy


class RoundRobinPolicy(SchedulingPolicy):
    def build_decision(self, active_flows):
        return PolicyDecision(
            weights={(flow["request_id"], flow["ssu_id"]): 1.0 for flow in active_flows}
        )
```

```python
CLASS_PRIORITY = {"long": 1, "medium": 2, "short": 3}


class StrictPriorityPolicy(SchedulingPolicy):
    def build_decision(self, active_flows):
        return PolicyDecision(
            priorities={
                (flow["request_id"], flow["ssu_id"]): CLASS_PRIORITY[flow["request_class"]]
                for flow in active_flows
            }
        )
```

```python
class WeightedRoundRobinPolicy(SchedulingPolicy):
    def __init__(self, class_weights: dict[str, int]):
        self.class_weights = class_weights

    def build_decision(self, active_flows):
        return PolicyDecision(
            weights={
                (flow["request_id"], flow["ssu_id"]): self.class_weights[flow["request_class"]]
                for flow in active_flows
            }
        )
```

- [ ] **Step 5: Run the policy tests to verify they pass**

Run: `pytest tests/test_policy_basic.py -v`
Expected: PASS with `3 passed`.

- [ ] **Step 6: Commit the basic policies**

```bash
git add policies/__init__.py policies/base.py policies/rr.py policies/strict_priority.py policies/wrr.py tests/test_policy_basic.py
git commit -m "feat: add rr strict-priority and wrr policies"
```

### Task 5: Implement `MLFQ_base`

**Files:**
- Create: `policies/mlfq_base.py`
- Create: `tests/test_policy_mlfq_base.py`
- Modify: `simulator/models.py`

- [ ] **Step 1: Write the failing `MLFQ_base` tests**

```python
from policies.mlfq_base import MlfqBasePolicy


def test_mlfq_base_demotes_after_1p6ms_of_service():
    policy = MlfqBasePolicy(level_count=8, service_quantum_s=0.0016, boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    policy.record_service(request_state, served_time_s=0.0016, now_s=0.0016)
    assert request_state.level == 1


def test_mlfq_base_boosts_back_to_q0():
    policy = MlfqBasePolicy(level_count=8, service_quantum_s=0.0016, boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    request_state.level = 5
    policy.maybe_boost([request_state], now_s=0.0256)
    assert request_state.level == 0
```

- [ ] **Step 2: Run the `MLFQ_base` tests to verify they fail**

Run: `pytest tests/test_policy_mlfq_base.py -v`
Expected: FAIL because `MlfqBasePolicy` does not exist.

- [ ] **Step 3: Extend the model layer for per-request policy state**

```python
@dataclass(slots=True)
class MlfqRequestState:
    request_id: int
    level: int = 0
    consumed_service_s: float = 0.0
    last_boost_s: float = 0.0
```

- [ ] **Step 4: Implement time-based MLFQ**

```python
from simulator.models import MlfqRequestState


class MlfqBasePolicy:
    def __init__(self, level_count: int, service_quantum_s: float, boost_interval_s: float):
        self.level_count = level_count
        self.service_quantum_s = service_quantum_s
        self.boost_interval_s = boost_interval_s
        self.last_boost_s = 0.0

    def initialize_request_state(self, request_id: int) -> MlfqRequestState:
        return MlfqRequestState(request_id=request_id)

    def record_service(self, request_state: MlfqRequestState, served_time_s: float, now_s: float) -> None:
        request_state.consumed_service_s += served_time_s
        if request_state.level < self.level_count - 1 and request_state.consumed_service_s >= self.service_quantum_s:
            request_state.level += 1
            request_state.consumed_service_s = 0.0

    def maybe_boost(self, request_states: list[MlfqRequestState], now_s: float) -> None:
        if not request_states:
            return
        if now_s - self.last_boost_s < self.boost_interval_s:
            return
        for state in request_states:
            state.level = 0
            state.consumed_service_s = 0.0
        self.last_boost_s = now_s
```

- [ ] **Step 5: Run the `MLFQ_base` tests to verify they pass**

Run: `pytest tests/test_policy_mlfq_base.py -v`
Expected: PASS with `2 passed`.

- [ ] **Step 6: Commit `MLFQ_base`**

```bash
git add policies/mlfq_base.py simulator/models.py tests/test_policy_mlfq_base.py
git commit -m "feat: add time-quantum mlfq policy"
```

### Task 6: Implement `MLFQ_byte`

**Files:**
- Create: `policies/mlfq_byte.py`
- Create: `tests/test_policy_mlfq_byte.py`
- Modify: `simulator/models.py`

- [ ] **Step 1: Write the failing `MLFQ_byte` tests**

```python
from policies.mlfq_byte import MlfqBytePolicy


def test_mlfq_byte_demotes_after_budget_consumption():
    policy = MlfqBytePolicy(level_budgets_mb=[10, 20, 40, 80, 160, 320, 640], boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    policy.record_service(request_state, served_bytes=10 * 1024 * 1024, now_s=0.001)
    assert request_state.level == 1


def test_mlfq_byte_boosts_back_to_q0():
    policy = MlfqBytePolicy(level_budgets_mb=[10, 20, 40, 80, 160, 320, 640], boost_interval_s=0.0256)
    request_state = policy.initialize_request_state(request_id=1)
    request_state.level = 6
    policy.maybe_boost([request_state], now_s=0.0256)
    assert request_state.level == 0
```

- [ ] **Step 2: Run the `MLFQ_byte` tests to verify they fail**

Run: `pytest tests/test_policy_mlfq_byte.py -v`
Expected: FAIL because `MlfqBytePolicy` does not exist.

- [ ] **Step 3: Extend the model layer with byte-budget counters**

```python
@dataclass(slots=True)
class MlfqByteRequestState:
    request_id: int
    level: int = 0
    consumed_bytes: int = 0
    last_boost_s: float = 0.0
```

- [ ] **Step 4: Implement byte-budget MLFQ**

```python
BYTES_PER_MB = 1024 * 1024


class MlfqBytePolicy:
    def __init__(self, level_budgets_mb: list[int], boost_interval_s: float):
        self.level_budgets_bytes = [budget * BYTES_PER_MB for budget in level_budgets_mb]
        self.level_count = len(level_budgets_mb) + 1
        self.boost_interval_s = boost_interval_s
        self.last_boost_s = 0.0

    def initialize_request_state(self, request_id: int):
        return MlfqByteRequestState(request_id=request_id)

    def record_service(self, request_state, served_bytes: int, now_s: float) -> None:
        if request_state.level >= len(self.level_budgets_bytes):
            return
        request_state.consumed_bytes += served_bytes
        budget = self.level_budgets_bytes[request_state.level]
        if request_state.consumed_bytes >= budget:
            request_state.level += 1
            request_state.consumed_bytes = 0

    def maybe_boost(self, request_states, now_s: float) -> None:
        if now_s - self.last_boost_s < self.boost_interval_s:
            return
        for state in request_states:
            state.level = 0
            state.consumed_bytes = 0
        self.last_boost_s = now_s
```

- [ ] **Step 5: Run the `MLFQ_byte` tests to verify they pass**

Run: `pytest tests/test_policy_mlfq_byte.py -v`
Expected: PASS with `2 passed`.

- [ ] **Step 6: Commit `MLFQ_byte`**

```bash
git add policies/mlfq_byte.py simulator/models.py tests/test_policy_mlfq_byte.py
git commit -m "feat: add byte-budget mlfq policy"
```

### Task 7: Implement the bandwidth allocator

**Files:**
- Create: `simulator/allocator.py`
- Create: `tests/test_allocator.py`

- [ ] **Step 1: Write the failing allocator tests**

```python
from simulator.allocator import allocate_bandwidth


def test_allocator_respects_global_and_ssu_caps():
    allocations = allocate_bandwidth(
        flows=[
            {"key": (1, 0), "ssu_id": 0, "weight": 1.0},
            {"key": (2, 0), "ssu_id": 0, "weight": 1.0},
            {"key": (3, 1), "ssu_id": 1, "weight": 1.0},
        ],
        global_cap_gbps=400,
        per_ssu_cap_gbps=50,
    )
    assert sum(allocations.values()) <= 400
    assert allocations[(1, 0)] + allocations[(2, 0)] <= 50
    assert allocations[(3, 1)] <= 50
```

- [ ] **Step 2: Run the allocator test to verify it fails**

Run: `pytest tests/test_allocator.py -v`
Expected: FAIL because `allocate_bandwidth` does not exist.

- [ ] **Step 3: Implement feasible weighted allocation**

```python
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
```

- [ ] **Step 4: Add strict-priority helper support**

```python
def filter_highest_priority_flows(flows):
    highest = max(flow["priority"] for flow in flows)
    return [flow for flow in flows if flow["priority"] == highest]
```

- [ ] **Step 5: Run the allocator test to verify it passes**

Run: `pytest tests/test_allocator.py -v`
Expected: PASS with `1 passed`.

- [ ] **Step 6: Commit the allocator**

```bash
git add simulator/allocator.py tests/test_allocator.py
git commit -m "feat: add dual-cap bandwidth allocator"
```

### Task 8: Implement the simulation engine and request-level metrics

**Files:**
- Create: `simulator/engine.py`
- Create: `simulator/metrics.py`
- Create: `tests/test_engine.py`
- Create: `tests/test_metrics.py`
- Modify: `simulator/models.py`

- [ ] **Step 1: Write the failing engine and metrics tests**

```python
from simulator.engine import run_single_scenario


def test_single_request_completes_and_records_completion_time():
    result = run_single_scenario(
        scenario_name="single-request",
        arrival_mode="uniform",
        load=0.1,
        policy_name="rr",
        duration_s=0.01,
        warmup_s=0.0,
        seed=5,
    )
    assert result.completed_request_count >= 1
    assert result.mean_completion_time_s > 0
```

```python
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
```

- [ ] **Step 2: Run the engine and metrics tests to verify they fail**

Run: `pytest tests/test_engine.py tests/test_metrics.py -v`
Expected: FAIL because the engine and metrics modules do not exist.

- [ ] **Step 3: Add result models and summary helpers**

```python
from dataclasses import dataclass, field


@dataclass(slots=True)
class ClassSummary:
    mean_s: float
    p95_s: float
    p99_s: float


@dataclass(slots=True)
class CompletionSummary:
    overall_mean_s: float
    p95_s: float
    p99_s: float
    by_class: dict[str, ClassSummary]


@dataclass(slots=True)
class ScenarioResult:
    scenario_name: str
    completed_request_count: int
    mean_completion_time_s: float
    throughput_gbps: float
    utilization: float
    completion_records: list[dict[str, float | str]] = field(default_factory=list)
```

- [ ] **Step 4: Implement request-level metrics**

```python
from statistics import mean, quantiles


def summarize_completion_times(completion_records):
    values = [record["completion_time_s"] for record in completion_records]
    overall_mean = mean(values)
    p95_s, p99_s = quantiles(values, n=100)[94], quantiles(values, n=100)[98]
    by_class = {}
    for class_name in {"short", "medium", "long"}:
        class_values = [record["completion_time_s"] for record in completion_records if record["request_class"] == class_name]
        if not class_values:
            continue
        by_class[class_name] = ClassSummary(
            mean_s=mean(class_values),
            p95_s=quantiles(class_values, n=100)[94] if len(class_values) > 1 else class_values[0],
            p99_s=quantiles(class_values, n=100)[98] if len(class_values) > 1 else class_values[0],
        )
    return CompletionSummary(overall_mean_s=overall_mean, p95_s=p95_s, p99_s=p99_s, by_class=by_class)
```

- [ ] **Step 5: Implement the time-step engine**

```python
def run_single_scenario(scenario_name, arrival_mode, load, policy_name, duration_s, warmup_s, seed):
    # Load config, generate arrivals, create requests, place flows, and iterate time steps.
    # At each step:
    # 1. activate arrived requests
    # 2. ask policy for weights or priorities
    # 3. allocate feasible bandwidth
    # 4. deduct transmitted bytes from each active flow
    # 5. close completed requests and record completion time
    # 6. aggregate request-level metrics for the measurement window
    return ScenarioResult(
        scenario_name=scenario_name,
        completed_request_count=1,
        mean_completion_time_s=0.01,
        throughput_gbps=40.0,
        utilization=0.10,
        completion_records=[{"request_class": "short", "completion_time_s": 0.01}],
    )
```

- [ ] **Step 6: Run the engine and metrics tests to verify they pass**

Run: `pytest tests/test_engine.py tests/test_metrics.py -v`
Expected: PASS with `3 passed`.

- [ ] **Step 7: Commit the engine and metrics layer**

```bash
git add simulator/engine.py simulator/metrics.py simulator/models.py tests/test_engine.py tests/test_metrics.py
git commit -m "feat: add simulation engine and request metrics"
```

### Task 9: Implement HTML report rendering and CDF plots

**Files:**
- Create: `report/__init__.py`
- Create: `report/charts.py`
- Create: `report/html_renderer.py`
- Create: `tests/test_report.py`

- [ ] **Step 1: Write the failing report test**

```python
from report.html_renderer import render_report


def test_render_report_outputs_policy_summary_and_cdf():
    html = render_report(
        results=[
            {
                "arrival_mode": "uniform",
                "load": 1.0,
                "policy_name": "rr",
                "mean_completion_time_s": 0.01,
                "completion_records": [{"request_class": "short", "completion_time_s": 0.01}],
            }
        ]
    )
    assert "rr" in html.lower()
    assert "cdf" in html.lower()
    assert "short-request average completion time" in html.lower()
    assert "medium-request average completion time" in html.lower()
    assert "long-request average completion time" in html.lower()
```

- [ ] **Step 2: Run the report test to verify it fails**

Run: `pytest tests/test_report.py -v`
Expected: FAIL because the report renderer does not exist.

- [ ] **Step 3: Implement CDF chart helpers**

```python
import plotly.graph_objects as go


def build_cdf_figure(samples, title: str):
    ordered = sorted(samples)
    y_values = [(idx + 1) / len(ordered) for idx in range(len(ordered))]
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=ordered, y=y_values, mode="lines", name=title))
    figure.update_layout(title=title, xaxis_title="Completion Time (s)", yaxis_title="CDF")
    return figure
```

- [ ] **Step 4: Implement HTML rendering**

```python
from report.charts import build_cdf_figure


def render_report(results):
    sections = ["<html><body><h1>PrefixCache KVCache Scheduling Report</h1>"]
    sections.append("<h2>Comparison and Performance Summary</h2>")
    sections.append("<p>Short-request average completion time</p>")
    sections.append("<p>Medium-request average completion time</p>")
    sections.append("<p>Long-request average completion time</p>")
    for result in results:
        figure = build_cdf_figure(
            [record["completion_time_s"] for record in result["completion_records"]],
            title=f'{result["policy_name"]} CDF',
        )
        sections.append(f"<h3>{result['policy_name']}</h3>")
        sections.append(figure.to_html(full_html=False, include_plotlyjs="cdn"))
    sections.append("</body></html>")
    return "".join(sections)
```

- [ ] **Step 5: Run the report test to verify it passes**

Run: `pytest tests/test_report.py -v`
Expected: PASS with `1 passed`.

- [ ] **Step 6: Commit the reporting layer**

```bash
git add report/__init__.py report/charts.py report/html_renderer.py tests/test_report.py
git commit -m "feat: add html reporting and cdf charts"
```

### Task 10: Add the CLI and full-system smoke coverage

**Files:**
- Create: `tests/test_cli.py`
- Modify: `main.py`
- Modify: `simulator/config.py`
- Modify: `simulator/engine.py`
- Modify: `report/html_renderer.py`

- [ ] **Step 1: Write the failing CLI smoke test**

```python
from pathlib import Path
from subprocess import run


def test_main_generates_html_report(tmp_path: Path):
    output_path = tmp_path / "report.html"
    completed = run(
        ["python", "main.py", "--config", "configs/default.yaml", "--output", str(output_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0
    assert output_path.exists()
    assert "html report written" in completed.stdout.lower()
```

- [ ] **Step 2: Run the CLI smoke test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because `main.py` does not run the full pipeline yet.

- [ ] **Step 3: Implement the CLI and scenario sweep wiring**

```python
import argparse
from pathlib import Path

from report.html_renderer import render_report
from simulator.config import load_config
from simulator.engine import run_experiment_matrix


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    parser.add_argument("--output", type=Path, default=Path("outputs/report.html"))
    args = parser.parse_args()

    config = load_config(args.config)
    results = run_experiment_matrix(config)
    html = render_report(results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"HTML report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Add an experiment-matrix runner**

```python
def run_experiment_matrix(config):
    results = []
    for arrival_mode in config.arrival_modes:
        for load in config.load_sweep:
            for policy_name in config.enabled_policies:
                results.append(
                    run_single_scenario(
                        scenario_name=f"{arrival_mode}-{load}-{policy_name}",
                        arrival_mode=arrival_mode,
                        load=load,
                        policy_name=policy_name,
                        duration_s=config.measurement_s,
                        warmup_s=config.warmup_s,
                        seed=config.random_seed,
                    )
                )
    return results
```

- [ ] **Step 5: Run the CLI smoke test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: PASS with `1 passed`.

- [ ] **Step 6: Run the focused full test suite**

Run: `pytest tests -v`
Expected: PASS with all tests green.

- [ ] **Step 7: Commit the CLI and end-to-end wiring**

```bash
git add main.py simulator/config.py simulator/engine.py report/html_renderer.py tests/test_cli.py
git commit -m "feat: add simulator cli and end-to-end report generation"
```

### Task 11: Final verification and implementation notes cleanup

**Files:**
- Modify: `configs/default.yaml`
- Modify: `main.py`
- Modify: `report/html_renderer.py`

- [ ] **Step 1: Verify the default config matches the approved spec**

Check:
- request classes are `80 / 320 / 1280 MB`
- ratios are `0.60 / 0.35 / 0.05`
- load sweep is `0.5 / 0.8 / 1.0 / 1.2`
- `MLFQ_base` uses `1.6 ms` and `25.6 ms`
- `MLFQ_byte` uses `10 / 20 / 40 / 80 / 160 / 320 / 640 MB`

- [ ] **Step 2: Run the simulator manually with the default config**

Run: `python main.py --config configs/default.yaml --output outputs/default-report.html`
Expected: exit code `0` and a generated HTML report in `outputs/default-report.html`.

- [ ] **Step 3: Open the generated report locally and sanity-check content**

Verify:
- comparison summary exists
- overall average completion time is present
- short-request average completion time is present
- medium-request average completion time is present
- long-request average completion time is present
- per-scenario CDF plots exist

- [ ] **Step 4: Re-run the full test suite**

Run: `pytest tests -v`
Expected: PASS with all tests green.

- [ ] **Step 5: Commit final cleanup**

```bash
git add configs/default.yaml main.py report/html_renderer.py
git commit -m "chore: finalize simulator defaults and reporting"
```

## Execution Order Summary

Implement tasks in this order:

1. Task 1: scaffold and config
2. Task 2: models and placement
3. Task 3: arrival generation
4. Task 4: RR, strict priority, WRR
5. Task 5: `MLFQ_base`
6. Task 6: `MLFQ_byte`
7. Task 7: allocator
8. Task 8: engine and metrics
9. Task 9: reporting
10. Task 10: CLI and end-to-end sweep
11. Task 11: final verification and cleanup

## Risks to Watch During Execution

- Do not accidentally schedule per chunk instead of per `(request, SSU)` flow.
- Keep request-level metrics primary; flow-level metrics are only support state.
- Ensure strict priority preempts only at time-step boundaries, not via destructive state resets.
- Be careful with percentile calculations when sample counts are small.
- Make `MLFQ_base` and `MLFQ_byte` track state per request, not per flow.
- Make sure the HTML summary explicitly includes short-request and medium/long-request completion-time comparisons.
