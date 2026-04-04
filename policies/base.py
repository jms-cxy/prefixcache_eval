from dataclasses import dataclass, field


FlowKey = tuple[int, int]


@dataclass(slots=True)
class PolicyDecision:
    weights: dict[FlowKey, float] = field(default_factory=dict)
    priorities: dict[FlowKey, int] = field(default_factory=dict)


class SchedulingPolicy:
    def build_decision(self, active_flows):
        raise NotImplementedError
