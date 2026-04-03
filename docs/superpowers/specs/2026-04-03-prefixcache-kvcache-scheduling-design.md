# PrefixCache KVCache Pull Scheduling Evaluation System Design

## 1. Goal

Build an offline simulation system in Python to evaluate how different priority scheduling algorithms affect request completion time in a PrefixCache KVCache pull scenario.

The system models a shared service fabric with:

- Global service rate of `400 Gbps` (`50 GB/s`)
- Configurable request arrival rate, with default offered load matched to system service rate
- Three request classes:
  - Short requests: `80 MB`, `60%`
  - Medium requests: `320 MB`, `35%`
  - Long requests: `1280 MB`, `5%`
- Configurable chunk size, default `10 MB`
- Configurable number of `SSU`s, default `32`
- Configurable per-SSU bandwidth cap, default `50 Gbps`

The main analysis target is request completion time under different scheduling strategies. The system must emphasize request-level results, especially:

- Overall average completion time
- Short-request average completion time
- Medium-request average completion time
- Long-request average completion time

The design does not impose a hard anti-starvation rule in the first version. Instead, long-request completion time is treated as an explicit evaluation metric.

## 2. Scope

This project is an offline simulator, not an online production scheduler.

The first version will:

- Generate synthetic workloads
- Simulate request placement and pull traffic
- Apply different scheduling policies
- Measure request completion time and related metrics
- Sweep multiple load levels
- Produce a self-contained HTML report with tables and CDF plots

The first version will not:

- Integrate with a real network stack
- Replay production traces
- Model packet headers, retransmission, congestion control, or topology-level routing
- Enforce hard fairness constraints beyond what emerges from the policies themselves

## 3. System Model

### 3.1 Request classes

The simulator models three request classes:

| Class | Size | Ratio |
| --- | ---: | ---: |
| Short | 80 MB | 60% |
| Medium | 320 MB | 35% |
| Long | 1280 MB | 5% |

These parameters must be configurable.

### 3.2 Chunking and placement

Each request is divided into chunks of configurable size, default `10 MB`.

Chunks are distributed uniformly across `SSU`s, with default SSU count `32`.

Placement is first produced at chunk granularity, but network transmission is not modeled as one flow per chunk.

### 3.3 Aggregated network flow model

For each request and each `SSU`, all KV blocks that belong to that request and reside on that `SSU` are aggregated into a single network flow.

Therefore:

- A request may have multiple active flows at the same time
- There is at most one active flow per `(request, SSU)` pair
- The number of concurrent flows for a request equals the number of `SSU`s that hold data for that request

The scheduling object is this aggregated `(request, SSU)` flow, not an individual chunk.

### 3.4 Service constraints

The system enforces two bandwidth limits:

- Global bandwidth cap: `400 Gbps`
- Per-SSU bandwidth cap: configurable, default `50 Gbps`

All active `(request, SSU)` flows compete for the global bandwidth budget. Flows that share an `SSU` additionally compete for that SSU's local bandwidth budget.

### 3.5 Scheduling semantics

The semantic model assumes packet-level preemptive scheduling with packet size `1 KB`, meaning packets from different active flows can be interleaved arbitrarily.

To keep the simulator efficient, the implementation uses small fixed time slices rather than exact packet-by-packet event simulation.

The selected approach is:

- Packet-level scheduling semantics
- Time-slice approximate simulation

This preserves the intended behavior while remaining practical for large parameter sweeps in Python.

## 4. Arrival Model

The simulator must support both of the following workload arrival models:

- `Poisson`
- `Uniform`

Both are first-class experiment modes.

Load is defined as:

`offered data rate / system service rate`

The default study sweeps multiple load levels rather than only testing `1.0x`.

## 5. Simulation Architecture

The simulator is organized into six modules.

### 5.1 Workload generator

Generates requests according to:

- arrival model
- target load
- class ratio
- class sizes

For a target load, the generator converts the class mixture into an arrival process whose average offered data rate matches the requested load multiple of the `400 Gbps` global capacity.

### 5.2 Placement builder

Builds request chunk placement and then aggregates all chunks that map to the same `(request, SSU)` pair into one flow record.

Output per request:

- request metadata
- per-SSU aggregated bytes
- derived active `(request, SSU)` flows

### 5.3 Simulation engine

Advances the system in fixed time steps.

Each time step performs:

1. Inject newly arrived requests
2. Materialize their aggregated `(request, SSU)` flows
3. Remove completed flows
4. Mark requests complete when all of their flows are complete
5. Ask the selected scheduler for service intent
6. Run the bandwidth allocator under global and per-SSU caps
7. Deduct transmitted bytes from each active flow
8. Update policy-specific state and metrics

### 5.4 Scheduler core

Provides a common interface for all policies.

Given the current active flow set and policy state, the scheduler emits either:

- priority levels, or
- relative service weights

The core simulator remains unchanged when adding new policies.

### 5.5 Bandwidth allocator

Transforms policy intent into feasible transmission rates under:

- the global `400 Gbps` cap
- each `SSU`'s local cap

This allocator is responsible for handling local SSU contention correctly.

### 5.6 Metrics and report renderer

Collects experiment outputs and renders a single self-contained HTML report with summary tables and plots.

## 6. Core Data Model

### 6.1 `RequestClass`

Defines:

- class name
- class size
- traffic ratio

### 6.2 `Request`

Stores:

- `request_id`
- `class`
- `arrival_time`
- `total_bytes`
- `remaining_bytes`
- `per_ssu_bytes`
- `start_time`
- `completion_time`
- policy-specific scheduling state

### 6.3 `RequestSsuFlow`

Represents one aggregated network flow for a request on one SSU.

Stores:

- `request_id`
- `ssu_id`
- `remaining_bytes`
- `served_bytes`
- current instantaneous allocation

### 6.4 `SSU`

Stores:

- `ssu_id`
- `bandwidth_cap`
- active flow membership

### 6.5 `PolicyState`

Holds scheduler-specific state such as:

- WRR weights
- MLFQ queue level
- MLFQ consumed service time
- MLFQ consumed service bytes
- boost timers

### 6.6 `SimulationConfig`

Contains all configurable parameters, including:

- service rates
- request classes
- chunk size
- SSU count
- arrival model
- load levels
- time step
- run duration
- warm-up duration
- policy parameters
- reporting options

## 7. Scheduling Policies

The first version includes five policies.

### 7.1 `RR`

Round Robin across all active `(request, SSU)` flows.

Rules:

- Every active flow has equal weight
- All active flows are treated identically
- Under equal conditions, each flow receives the same target service share

This is the baseline fairness policy at flow granularity.

### 7.2 `Strict Priority`

Fixed class priority:

- Short: highest
- Medium: middle
- Long: lowest

Rules:

- Short flows are served before medium flows
- Medium flows are served before long flows
- Lower-priority flows are preempted whenever higher-priority work exists
- Within a priority class, active flows share service by RR

This policy is intentionally aggressive and may strongly penalize long requests under heavy load.

### 7.3 `WRR`

Weighted Round Robin across active `(request, SSU)` flows with class-based weights.

Default class weights:

- Short: `10`
- Medium: `4`
- Long: `2`

Rules:

- Weights are attached to flows according to the parent request class
- Higher-weight flows receive a larger target share
- This is not strict preemption; lower-weight flows still make progress if capacity remains
- Within the same class, flows share that class's budget evenly

Weights must be configurable.

### 7.4 `MLFQ_base`

Classic time-based multi-level feedback queue variant.

Rules:

- There are `8` queues: `Q0 ... Q7`
- `Q0` is highest priority, `Q7` is lowest priority
- Every new request starts in `Q0`
- Queue level is stored per request, and all flows of the same request inherit that request's current queue level
- Queue scheduling is preemptive absolute priority across levels
- Within the same queue, active flows are served by RR

Default parameters:

- Per-level service quantum: fixed `1.6 ms`
- Periodic boost interval: fixed `25.6 ms`

Demotion rule:

- A request accumulates service time only in simulation steps where it receives non-zero service
- Once its accumulated service time at the current level reaches `1.6 ms`, it is demoted to the next queue
- Requests at `Q7` remain there until completion or until the next periodic boost

Boost rule:

- Every `25.6 ms`, all unfinished requests are promoted back to `Q0`

### 7.5 `MLFQ_byte`

Byte-budget MLFQ variant designed for transmission systems.

Rules:

- Same queue structure as `MLFQ_base`
- Queue level is stored per request
- All flows of the same request inherit the same queue level
- Queue scheduling is preemptive absolute priority across levels
- Within the same queue, active flows are served by RR

Default per-level byte budgets:

- `Q0`: `10 MB`
- `Q1`: `20 MB`
- `Q2`: `40 MB`
- `Q3`: `80 MB`
- `Q4`: `160 MB`
- `Q5`: `320 MB`
- `Q6`: `640 MB`
- `Q7`: no further budget limit

Demotion rule:

- Each request accumulates all served bytes across all of its active SSU flows
- When the accumulated served bytes at the current level reach that level's byte budget, the request is demoted

Boost rule:

- Periodic boost interval defaults to `25.6 ms`
- All unfinished requests are promoted back to `Q0` at each boost

This policy is expected to align more naturally with data-transfer semantics than time-based MLFQ.

## 8. Simulation Step and Resource Allocation

### 8.1 Time-stepped execution

The simulator uses a fixed time step.

Recommended default:

- `10 us`

Rationale:

- Small enough to approximate packet-level preemption
- Much smaller than the `1.6 ms` MLFQ time quantum
- Still feasible for Python-based repeated experiments

### 8.2 Per-step execution order

At each simulation step:

1. Add newly arrived requests
2. Create or activate the request's aggregated `(request, SSU)` flows
3. Query the scheduler for priorities or weights
4. Allocate feasible bandwidth
5. Transmit bytes for the current step
6. Update request and policy state
7. Close finished flows
8. Close finished requests and record completion time
9. Record metrics if the simulator is in the measurement window

### 8.3 Allocation under dual constraints

Bandwidth allocation must respect both:

- system-wide total bandwidth
- per-SSU bandwidth limits

Required behavior:

- Policy output defines desired service ordering or weighting
- The allocator computes feasible rates for all active flows
- If flows on one SSU oversubscribe that SSU's local bandwidth cap, they must be throttled locally
- Local throttling on one SSU must not incorrectly throttle unrelated flows on other SSUs
- Remaining globally available bandwidth can be redistributed to other eligible flows when possible

Implementation guidance:

- Use a priority-aware and weight-aware approximate allocator
- Keep scheduler logic separate from physical bandwidth feasibility logic

## 9. Statistics and Evaluation Metrics

The main reporting unit is the request, not the flow.

Primary metrics:

- Overall average request completion time
- Short-request average completion time
- Medium-request average completion time
- Long-request average completion time
- Overall `P95` request completion time
- Overall `P99` request completion time
- Short-request `P95` and `P99`
- Medium-request `P95` and `P99`
- Long-request `P95` and `P99`
- Average throughput
- Average utilization

Flow-level metrics may exist internally for debugging, but the report must focus on request-level outcomes.

## 10. Experiment Matrix

The default experiment matrix is:

### 10.1 Arrival model

- `Poisson`
- `Uniform`

### 10.2 Load sweep

- `0.5x`
- `0.8x`
- `1.0x`
- `1.2x`

### 10.3 Policy sweep

- `RR`
- `Strict Priority`
- `WRR`
- `MLFQ_base`
- `MLFQ_byte`

This yields `2 x 4 x 5 = 40` baseline scenarios.

### 10.4 Repetitions

Recommended defaults:

- `Poisson`: repeated runs, default `5`
- `Uniform`: default `1` to `3`

Reports should aggregate repeated runs into mean results, with optional variance or standard deviation where useful.

## 11. Fixed-Duration Simulation Mode

The default simulation mode is fixed run duration rather than fixed request count.

Recommended defaults:

- warm-up: `0.5 s`
- measurement window: `2.0 s`

Only requests completed during the measurement window should contribute to steady-state metrics, subject to the final implementation's exact accounting convention.

## 12. HTML Report Requirements

The simulator must generate a self-contained HTML report.

### 12.1 Overview section

Include:

- report timestamp
- system configuration summary
- request class summary
- arrival modes
- load sweep
- policy list

### 12.2 Summary tables

Include sortable or clearly structured comparisons with at least:

- overall average completion time
- short average completion time
- medium average completion time
- long average completion time
- overall `P95 / P99`
- throughput
- utilization

### 12.3 Per-scenario analysis

For each `(arrival model, load)` pair, show:

- policy comparison table
- CDF plots
- key observations

### 12.4 CDF plots

The report must include request completion time CDF plots for:

- all requests
- short requests
- medium requests
- long requests

For each scenario, multiple policies should appear on the same plot for easy comparison.

### 12.5 Comparison and performance summary

The report must include a comparison-focused summary section that explicitly discusses:

- overall average completion time
- short-request average completion time
- medium-request average completion time
- long-request average completion time
- combined interpretation for medium and long requests when useful
- how each policy trades off mean completion time against long-request delay

This section is intended to make the policy trade-offs easy to understand without reading every table and chart.

### 12.6 Appendix

Include:

- full configuration dump
- policy parameters
- random seeds
- repetition counts
- implementation notes if needed

## 13. Configuration

The first version should use a central configuration file, such as YAML or JSON, for all tunable parameters.

Default parameters should include:

- `global_bandwidth_gbps = 400`
- `per_ssu_bandwidth_gbps = 50`
- `ssu_count = 32`
- `chunk_size_mb = 10`
- `packet_size_kb = 1`
- `time_step_us = 10`
- request class definitions
- arrival model definitions
- load sweep values
- warm-up duration
- measurement duration
- WRR weights
- MLFQ queue count
- MLFQ_base quantum and boost
- MLFQ_byte budgets and boost
- report output path

## 14. Proposed Code Layout

Recommended project structure:

```text
simulator/
  config.py
  models.py
  generator.py
  placement.py
  engine.py
  allocator.py
  metrics.py
policies/
  rr.py
  strict_priority.py
  wrr.py
  mlfq_base.py
  mlfq_byte.py
report/
  charts.py
  html_renderer.py
configs/
  default.yaml
outputs/
main.py
```

The structure should preserve clear separation between:

- workload generation
- scheduling logic
- bandwidth feasibility
- metrics collection
- report rendering

## 15. Risks and Validation Notes

Key risks:

- Python performance may become a bottleneck if time steps are too small and sweeps are too large
- Dual-constraint bandwidth allocation may dominate runtime if implemented naively
- Completion-time accounting around warm-up and measurement windows must be defined carefully
- Strict Priority may severely degrade long-request outcomes at high load, which is expected behavior rather than necessarily a bug

Validation recommendations:

- Cross-check total transmitted bytes against offered load and measured throughput
- Verify that no SSU exceeds its configured local bandwidth cap
- Verify that total allocation never exceeds `400 Gbps`
- Run small sanity scenarios where expected behavior is obvious, such as one request or one SSU
- Compare `MLFQ_base` and `MLFQ_byte` under the same seed to ensure policy differences are reflected only through demotion semantics

## 16. Next Step

After this design is approved and reviewed, the next step is to create an implementation plan for the simulator, following the `writing-plans` workflow.
