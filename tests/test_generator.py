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
