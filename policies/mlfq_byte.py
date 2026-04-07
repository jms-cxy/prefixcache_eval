from simulator.models import MlfqByteRequestState
from policies.base import PolicyDecision


BYTES_PER_MB = 1024 * 1024


class MlfqBytePolicy:
    def __init__(self, level_budgets_mb: list[int], boost_interval_s: float):
        self.level_budgets_bytes = [budget * BYTES_PER_MB for budget in level_budgets_mb]
        self.level_count = len(level_budgets_mb) + 1
        self.boost_interval_s = boost_interval_s
        self.last_boost_s = 0.0

    def initialize_request_state(self, request_id: int) -> MlfqByteRequestState:
        return MlfqByteRequestState(request_id=request_id)

    def record_service(self, request_state: MlfqByteRequestState, served_bytes: int, now_s: float) -> None:
        if request_state.level >= len(self.level_budgets_bytes):
            return
        request_state.consumed_bytes += served_bytes
        budget = self.level_budgets_bytes[request_state.level]
        if request_state.consumed_bytes >= budget:
            request_state.level += 1
            request_state.consumed_bytes = 0

    def maybe_boost(self, request_states: list[MlfqByteRequestState], now_s: float) -> None:
        if now_s - self.last_boost_s < self.boost_interval_s:
            return
        for state in request_states:
            state.level = 0
            state.consumed_bytes = 0
        self.last_boost_s = now_s

    def build_decision(self, active_flows, request_states: dict[int, MlfqByteRequestState]) -> PolicyDecision:
        return PolicyDecision(
            priorities={
                (flow["request_id"], flow["ssu_id"]): self.level_count - request_states[flow["request_id"]].level
                for flow in active_flows
            }
        )
