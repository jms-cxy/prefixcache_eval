import random


def build_arrival_schedule(
    arrival_mode: str,
    request_rate_qps: float,
    duration_s: float,
    seed: int,
) -> list[float]:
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


def sample_request_class(class_ratios: dict[str, float], rng: random.Random) -> str:
    ticket = rng.random()
    cumulative = 0.0
    for class_name, ratio in class_ratios.items():
        cumulative += ratio
        if ticket <= cumulative:
            return class_name
    return next(reversed(class_ratios))
