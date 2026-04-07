# PrefixCache MLFQ Optimization Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add optimized MLFQ variants that keep short-request completion time low while preventing long-request starvation.

**Architecture:** Preserve the existing `mlfq_base` and `mlfq_byte` policies as baselines, and add `mlfq_base_opt` / `mlfq_byte_opt` as new policies. The optimized variants keep cross-level preemptive priority but add same-level weighted sharing plus request aging promotion, with more suitable quanta / byte budgets to reduce short-request latency and avoid long-request starvation.

**Tech Stack:** Python 3.14, pytest, PyYAML, Plotly, standard library dataclasses/pathlib/statistics/random

---

## Planned File Changes

- Modify: `simulator/config.py`
  Responsibility: add config dataclasses and YAML loading for optimized MLFQ policies.
- Modify: `simulator/engine.py`
  Responsibility: instantiate optimized policies, wire their state updates, and include them in experiment execution.
- Modify: `simulator/models.py`
  Responsibility: extend per-request MLFQ state with `last_served_time_s`.
- Create: `policies/mlfq_base_opt.py`
  Responsibility: optimized time-based MLFQ with per-level quanta, same-level class WRR, and aging promotion.
- Create: `policies/mlfq_byte_opt.py`
  Responsibility: optimized byte-budget MLFQ with same-level class WRR and aging promotion.
- Modify: `tests/test_config.py`
  Responsibility: cover loading optimized MLFQ defaults.
- Create: `tests/test_policy_mlfq_base_opt.py`
  Responsibility: cover demotion, aging, and same-level weighting for `mlfq_base_opt`.
- Create: `tests/test_policy_mlfq_byte_opt.py`
  Responsibility: cover demotion, aging, and same-level weighting for `mlfq_byte_opt`.
- Create: `configs/mlfq-opt-study.yaml`
  Responsibility: focused study config comparing baseline and optimized policies under `load=1.0, 1.2`.

## Task 1: Add config support for optimized MLFQ policies

**Files:**
- Modify: `simulator/config.py`
- Modify: `tests/test_config.py`

- [ ] **Step 1: Write the failing config assertions**

```python
assert config.policies["mlfq_base_opt"].level_quanta_ms == [1.6, 3.2, 6.4, 12.8, 25.6, 25.6, 25.6]
assert config.policies["mlfq_base_opt"].aging_threshold_ms == 6.4
assert config.policies["mlfq_base_opt"].same_level_class_weights == {"short": 4, "medium": 2, "long": 1}
assert config.policies["mlfq_byte_opt"].level_budgets_mb == [8, 16, 32, 64, 128, 256, 512]
assert config.policies["mlfq_byte_opt"].aging_threshold_ms == 8.0
```

- [ ] **Step 2: Run the config test to verify it fails**

Run: `python -m pytest tests/test_config.py -v -p no:cacheprovider`
Expected: FAIL because optimized policy configs are not loaded yet.

- [ ] **Step 3: Implement optimized policy config dataclasses and loader support**

Add:
- `MlfqBaseOptPolicyConfig`
- `MlfqByteOptPolicyConfig`

Wire them into `SimulationConfig.policies` loading with the defaults above.

- [ ] **Step 4: Run the config test to verify it passes**

Run: `python -m pytest tests/test_config.py -v -p no:cacheprovider`
Expected: PASS

## Task 2: Extend MLFQ request state for aging

**Files:**
- Modify: `simulator/models.py`

- [ ] **Step 1: Add `last_served_time_s` to MLFQ request state models**

Update:
- `MlfqRequestState`
- `MlfqByteRequestState`

with a `last_served_time_s: float = 0.0` field.

- [ ] **Step 2: Do not run a separate test here**

This change will be covered by the policy tests in Tasks 3 and 4.

## Task 3: Implement `mlfq_base_opt`

**Files:**
- Create: `policies/mlfq_base_opt.py`
- Create: `tests/test_policy_mlfq_base_opt.py`

- [ ] **Step 1: Write failing tests for `mlfq_base_opt`**

Cover:
- demotion after current-level quantum consumption
- same-level class weights in `build_decision`
- aging promotion after waiting beyond threshold

Example skeleton:

```python
def test_mlfq_base_opt_uses_same_level_class_weights():
    ...
    assert decision.weights[(1, 0)] == 4
    assert decision.weights[(2, 0)] == 1
```

```python
def test_mlfq_base_opt_promotes_waiting_request():
    ...
    assert request_state.level == 1
```

- [ ] **Step 2: Run the optimized base policy tests to verify they fail**

Run: `python -m pytest tests/test_policy_mlfq_base_opt.py -v -p no:cacheprovider`
Expected: FAIL because the policy does not exist.

- [ ] **Step 3: Implement `mlfq_base_opt`**

Behavior:
- derive `level_count = len(level_quanta_s) + 1`
- each request starts at `level=0`
- `record_service()` updates `consumed_service_s` and `last_served_time_s`
- demote one level when consumed service reaches the current level quantum
- `maybe_promote_waiting()` lifts a waiting request by one level when `now_s - last_served_time_s >= aging_threshold_s`
- `maybe_boost()` resets all requests to `level=0` periodically
- `build_decision()` returns:
  - priority = `level_count - level`
  - weight = class weight for flows whose request is in the highest active level

- [ ] **Step 4: Run the optimized base policy tests to verify they pass**

Run: `python -m pytest tests/test_policy_mlfq_base_opt.py -v -p no:cacheprovider`
Expected: PASS

## Task 4: Implement `mlfq_byte_opt`

**Files:**
- Create: `policies/mlfq_byte_opt.py`
- Create: `tests/test_policy_mlfq_byte_opt.py`

- [ ] **Step 1: Write failing tests for `mlfq_byte_opt`**

Cover:
- demotion after level byte budget consumption
- same-level class weights in `build_decision`
- aging promotion after waiting beyond threshold

- [ ] **Step 2: Run the optimized byte policy tests to verify they fail**

Run: `python -m pytest tests/test_policy_mlfq_byte_opt.py -v -p no:cacheprovider`
Expected: FAIL because the policy does not exist.

- [ ] **Step 3: Implement `mlfq_byte_opt`**

Behavior:
- derive `level_count = len(level_budgets_bytes) + 1`
- each request starts at `level=0`
- `record_service()` updates `consumed_bytes` and `last_served_time_s`
- demote one level when served bytes at the current level reach the current budget
- `maybe_promote_waiting()` lifts a waiting request by one level when `now_s - last_served_time_s >= aging_threshold_s`
- `maybe_boost()` resets all requests to `level=0` periodically
- `build_decision()` returns priority plus same-level class weight just like `mlfq_base_opt`

- [ ] **Step 4: Run the optimized byte policy tests to verify they pass**

Run: `python -m pytest tests/test_policy_mlfq_byte_opt.py -v -p no:cacheprovider`
Expected: PASS

## Task 5: Wire optimized policies into the engine

**Files:**
- Modify: `simulator/engine.py`

- [ ] **Step 1: Extend policy instantiation and state updates**

Add support for:
- `mlfq_base_opt`
- `mlfq_byte_opt`

Ensure:
- request state is initialized for both
- `maybe_promote_waiting()` is invoked before building a decision
- `record_service()` is invoked after each step for requests that got service

- [ ] **Step 2: Add a focused engine-level regression**

Extend `tests/test_engine.py` with a minimal scenario that proves the optimized policies can run end-to-end and produce request completions.

- [ ] **Step 3: Run focused engine and policy tests**

Run:
`python -m pytest tests/test_engine.py tests/test_policy_mlfq_base_opt.py tests/test_policy_mlfq_byte_opt.py -v -p no:cacheprovider`

Expected: PASS

## Task 6: Add focused study configuration

**Files:**
- Create: `configs/mlfq-opt-study.yaml`

- [ ] **Step 1: Create a focused comparison config**

Use:
- `arrival_modes: [poisson, uniform]`
- `load_sweep: [1.0]`
- `enabled_policies: [rr, wrr, mlfq_base, mlfq_byte, mlfq_base_opt, mlfq_byte_opt]`
- reuse existing request class, bandwidth, and `5.0s` measurement defaults

- [ ] **Step 2: No dedicated test**

Validation comes from running the simulator with this config.

## Task 7: Run focused verification and generate report

**Files:**
- Modify: `configs/default.yaml` only if needed after validation
- Output: `outputs/mlfq-opt-study-report.html`

- [ ] **Step 1: Run the full test suite**

Run:
`python -m pytest tests -v -p no:cacheprovider`

Expected: PASS

- [ ] **Step 2: Generate the focused study report**

Run:
`python main.py --config configs/mlfq-opt-study.yaml --output outputs/mlfq-opt-study-report.html`

- [ ] **Step 3: Extract the key comparison metrics**

Summarize:
- `short-request average completion time`
- `overall average completion time`
- `overall P90`
- `completed long requests`
- `unfinished long requests`

for:
- `rr`
- `wrr`
- `mlfq_base`
- `mlfq_byte`
- `mlfq_base_opt`
- `mlfq_byte_opt`

Only evaluate the `load = 1.0` scenarios for this first validation pass.

- [ ] **Step 4: Verify whether optimization goals were met**

Success criteria:
- optimized MLFQ short-request latency is materially lower than the original MLFQ
- optimized MLFQ does not show long-request starvation
- optimized MLFQ is meaningfully closer to `WRR` than the original MLFQ baselines
