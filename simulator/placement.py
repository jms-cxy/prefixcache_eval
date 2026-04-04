import random
from collections import defaultdict

from simulator.models import BYTES_PER_MB, RequestSsuFlow


def build_request_flows(request, chunk_size_mb: int, ssu_count: int, placement_seed: int):
    rng = random.Random(f"{placement_seed}:{request.request_id}")
    per_ssu_bytes = defaultdict(int)
    remaining_mb = request.request_class.size_mb
    while remaining_mb > 0:
        current_chunk_mb = min(chunk_size_mb, remaining_mb)
        ssu_id = rng.randrange(ssu_count)
        per_ssu_bytes[ssu_id] += current_chunk_mb * BYTES_PER_MB
        remaining_mb -= current_chunk_mb
    return [
        RequestSsuFlow(
            request_id=request.request_id,
            ssu_id=ssu_id,
            total_bytes=total_bytes,
            remaining_bytes=total_bytes,
        )
        for ssu_id, total_bytes in sorted(per_ssu_bytes.items())
    ]
