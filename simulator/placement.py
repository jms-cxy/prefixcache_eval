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
