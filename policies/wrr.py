from policies.base import PolicyDecision, SchedulingPolicy


class WeightedRoundRobinPolicy(SchedulingPolicy):
    def __init__(self, class_weights: dict[str, int]):
        self.class_weights = class_weights

    def build_decision(self, active_flows):
        return PolicyDecision(
            weights={
                (flow["request_id"], flow["ssu_id"]): self.class_weights[flow["request_class"]]
                for flow in active_flows
            }
        )
