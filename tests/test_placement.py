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


def test_build_request_flows_preserves_remainder_bytes():
    request = Request.create(
        request_id=2,
        request_class=RequestClass(name="custom", size_mb=25, ratio=1.0),
        arrival_time_s=0.0,
    )
    flows = build_request_flows(
        request=request,
        chunk_size_mb=10,
        ssu_count=4,
        placement_seed=7,
    )
    assert sum(flow.total_bytes for flow in flows) == 25 * 1024 * 1024
