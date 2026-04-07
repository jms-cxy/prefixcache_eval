from policies.base import PolicyDecision
from simulator.models import MlfqRequestState


class MlfqBaseOptPolicy:
    def __init__(
        self,
        level_quanta_s: list[float],
        boost_interval_s: float,
        aging_threshold_s: float,
        same_level_class_weights: dict[str, int],
    ):
        self.level_quanta_s = [float(value) for value in level_quanta_s]
        self.level_count = len(self.level_quanta_s) + 1
        self.boost_interval_s = boost_interval_s
        self.aging_threshold_s = aging_threshold_s
        self.same_level_class_weights = dict(same_level_class_weights)
        self.last_boost_s = 0.0

    def initialize_request_state(self, request_id: int, now_s: float = 0.0) -> MlfqRequestState:
        return MlfqRequestState(
            request_id=request_id,
            last_boost_s=now_s,
            last_served_time_s=now_s,
        )

    def record_service(
        self,
        request_state: MlfqRequestState,
        served_time_s: float,
        now_s: float,
    ) -> None:
        request_state.last_served_time_s = now_s
        if request_state.level >= len(self.level_quanta_s):
            return
        request_state.consumed_service_s += served_time_s
        level_quantum_s = self.level_quanta_s[request_state.level]
        if request_state.consumed_service_s + 1e-15 >= level_quantum_s:
            request_state.level = min(request_state.level + 1, self.level_count - 1)
            request_state.consumed_service_s = 0.0

    def maybe_promote_waiting(
        self,
        request_states: dict[int, MlfqRequestState],
        now_s: float,
    ) -> None:
        for request_state in request_states.values():
            if request_state.level <= 0:
                continue
            if now_s - request_state.last_served_time_s + 1e-15 < self.aging_threshold_s:
                continue
            request_state.level -= 1
            request_state.consumed_service_s = 0.0
            request_state.last_served_time_s = now_s

    def maybe_boost(self, request_states: list[MlfqRequestState], now_s: float) -> None:
        if not request_states:
            return
        if now_s - self.last_boost_s + 1e-15 < self.boost_interval_s:
            return
        for request_state in request_states:
            request_state.level = 0
            request_state.consumed_service_s = 0.0
            request_state.last_boost_s = now_s
        self.last_boost_s = now_s

    def build_decision(
        self,
        active_flows,
        request_states: dict[int, MlfqRequestState],
    ) -> PolicyDecision:
        return PolicyDecision(
            weights={
                (flow["request_id"], flow["ssu_id"]): self.same_level_class_weights.get(
                    flow["request_class"],
                    1,
                )
                for flow in active_flows
            },
            priorities={
                (flow["request_id"], flow["ssu_id"]): self.level_count
                - request_states[flow["request_id"]].level
                for flow in active_flows
            },
        )
