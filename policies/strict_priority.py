from policies.base import PolicyDecision, SchedulingPolicy


CLASS_PRIORITY = {"long": 1, "medium": 2, "short": 3}


class StrictPriorityPolicy(SchedulingPolicy):
    def build_decision(self, active_flows):
        return PolicyDecision(
            priorities={
                (flow["request_id"], flow["ssu_id"]): CLASS_PRIORITY[flow["request_class"]]
                for flow in active_flows
            }
        )
