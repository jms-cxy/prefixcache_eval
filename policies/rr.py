from policies.base import PolicyDecision, SchedulingPolicy


class RoundRobinPolicy(SchedulingPolicy):
    def build_decision(self, active_flows):
        return PolicyDecision(
            weights={(flow["request_id"], flow["ssu_id"]): 1.0 for flow in active_flows}
        )
