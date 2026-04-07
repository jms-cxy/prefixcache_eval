from simulator.models import MlfqRequestState
from policies.base import PolicyDecision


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

    def build_decision(self, active_flows, request_states: dict[int, MlfqRequestState]) -> PolicyDecision:
        return PolicyDecision(
            priorities={
                (flow["request_id"], flow["ssu_id"]): self.level_count - request_states[flow["request_id"]].level
                for flow in active_flows
            }
        )
