"""
Service Cloud Case Automation — models omni-channel routing, case entitlements,
SLA management, and case automation frameworks for enterprise Service Cloud platforms.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class CasePriority(Enum):
    P1_CRITICAL = 1
    P2_HIGH = 2
    P3_MEDIUM = 3
    P4_LOW = 4


class CaseStatus(Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"


class ChannelType(Enum):
    EMAIL = "email"
    PHONE = "phone"
    CHAT = "chat"
    SOCIAL = "social"
    SELF_SERVICE = "self_service"
    FIELD_SERVICE = "field_service"


class EntitlementStatus(Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    SUSPENDED = "suspended"


@dataclass
class SLAMilestone:
    name: str
    target_hours: float
    completed: bool = False
    completed_at: Optional[float] = None

    def complete(self) -> None:
        self.completed = True
        self.completed_at = time.time()


@dataclass
class Entitlement:
    entitlement_id: str
    name: str
    account_id: str
    status: EntitlementStatus = EntitlementStatus.ACTIVE
    response_hours: float = 4.0    # SLA: initial response
    resolution_hours: float = 24.0  # SLA: case resolution
    cases_remaining: Optional[int] = None  # None = unlimited

    def consume_case(self) -> bool:
        """Consume one case from entitlement. Returns False if exhausted."""
        if self.status != EntitlementStatus.ACTIVE:
            return False
        if self.cases_remaining is not None:
            if self.cases_remaining <= 0:
                return False
            self.cases_remaining -= 1
        return True

    @property
    def is_active(self) -> bool:
        return self.status == EntitlementStatus.ACTIVE


@dataclass
class RoutingRule:
    rule_id: str
    name: str
    channel: ChannelType
    priority: CasePriority
    target_queue: str
    required_skills: List[str] = field(default_factory=list)
    active: bool = True

    def matches(self, channel: ChannelType, priority: CasePriority) -> bool:
        return self.active and self.channel == channel and self.priority == priority


@dataclass
class ServiceCase:
    case_id: str
    subject: str
    account_id: str
    priority: CasePriority
    channel: ChannelType
    status: CaseStatus = CaseStatus.NEW
    assigned_queue: str = ""
    assigned_agent: str = ""
    entitlement: Optional[Entitlement] = None
    created_at: float = field(default_factory=time.time)
    resolved_at: Optional[float] = None
    milestones: List[SLAMilestone] = field(default_factory=list)

    def assign_to_queue(self, queue: str) -> None:
        self.assigned_queue = queue
        if self.status == CaseStatus.NEW:
            self.status = CaseStatus.IN_PROGRESS

    def assign_to_agent(self, agent: str) -> None:
        self.assigned_agent = agent

    def escalate(self) -> None:
        self.status = CaseStatus.ESCALATED

    def resolve(self) -> None:
        self.status = CaseStatus.RESOLVED
        self.resolved_at = time.time()

    def close(self) -> None:
        if self.status != CaseStatus.RESOLVED:
            raise ValueError("Case must be resolved before closing")
        self.status = CaseStatus.CLOSED

    def add_milestone(self, milestone: SLAMilestone) -> None:
        self.milestones.append(milestone)

    @property
    def resolution_time_hours(self) -> Optional[float]:
        if self.resolved_at:
            return (self.resolved_at - self.created_at) / 3600.0
        return None

    @property
    def sla_response_target_hours(self) -> Optional[float]:
        if self.entitlement:
            return self.entitlement.response_hours
        priority_defaults = {
            CasePriority.P1_CRITICAL: 1.0,
            CasePriority.P2_HIGH: 4.0,
            CasePriority.P3_MEDIUM: 8.0,
            CasePriority.P4_LOW: 24.0,
        }
        return priority_defaults.get(self.priority)

    @property
    def is_open(self) -> bool:
        return self.status not in (CaseStatus.RESOLVED, CaseStatus.CLOSED)


class OmniChannelRouter:
    """
    Models Salesforce Omni-Channel routing for Service Cloud:
    routes incoming cases to appropriate queues based on channel, priority,
    and routing rule configuration.
    """

    def __init__(self):
        self._routing_rules: List[RoutingRule] = []
        self._queue_workloads: Dict[str, int] = {}

    def add_routing_rule(self, rule: RoutingRule) -> None:
        self._routing_rules.append(rule)

    def route_case(self, case: ServiceCase) -> Optional[str]:
        """Find the best matching queue for a case. Returns queue name or None."""
        matching_rules = [
            r for r in self._routing_rules
            if r.matches(case.channel, case.priority)
        ]
        if not matching_rules:
            return None
        # Pick rule with least-loaded target queue
        best_rule = min(
            matching_rules,
            key=lambda r: self._queue_workloads.get(r.target_queue, 0)
        )
        self._queue_workloads[best_rule.target_queue] = (
            self._queue_workloads.get(best_rule.target_queue, 0) + 1
        )
        return best_rule.target_queue

    def get_queue_workload(self, queue: str) -> int:
        return self._queue_workloads.get(queue, 0)

    def complete_case(self, queue: str) -> None:
        if queue in self._queue_workloads and self._queue_workloads[queue] > 0:
            self._queue_workloads[queue] -= 1


class ServiceCloudAutomation:
    """
    Service Cloud case lifecycle management with omni-channel routing,
    entitlement consumption, SLA milestone tracking, and automation metrics.
    """

    def __init__(self):
        self._cases: Dict[str, ServiceCase] = {}
        self._entitlements: Dict[str, Entitlement] = {}
        self._router = OmniChannelRouter()

    def add_routing_rule(self, rule: RoutingRule) -> None:
        self._router.add_routing_rule(rule)

    def register_entitlement(self, entitlement: Entitlement) -> None:
        self._entitlements[entitlement.entitlement_id] = entitlement

    def get_entitlement_for_account(self, account_id: str) -> Optional[Entitlement]:
        return next(
            (e for e in self._entitlements.values()
             if e.account_id == account_id and e.is_active),
            None
        )

    def create_case(self, case: ServiceCase) -> ServiceCase:
        # Attach entitlement if available
        if not case.entitlement:
            entitlement = self.get_entitlement_for_account(case.account_id)
            if entitlement:
                entitlement.consume_case()
                case.entitlement = entitlement

        # Auto-route via omni-channel
        queue = self._router.route_case(case)
        if queue:
            case.assign_to_queue(queue)

        # Set up SLA milestones
        if case.sla_response_target_hours:
            case.add_milestone(SLAMilestone("Initial Response", case.sla_response_target_hours))

        self._cases[case.case_id] = case
        return case

    def get_case(self, case_id: str) -> ServiceCase:
        if case_id not in self._cases:
            raise KeyError(f"Case '{case_id}' not found")
        return self._cases[case_id]

    def get_open_cases(self) -> List[ServiceCase]:
        return [c for c in self._cases.values() if c.is_open]

    def get_cases_by_priority(self, priority: CasePriority) -> List[ServiceCase]:
        return [c for c in self._cases.values() if c.priority == priority]

    def get_cases_by_queue(self, queue: str) -> List[ServiceCase]:
        return [c for c in self._cases.values() if c.assigned_queue == queue]

    def average_resolution_time_hours(self) -> float:
        resolved = [c for c in self._cases.values() if c.resolution_time_hours is not None]
        if not resolved:
            return 0.0
        return sum(c.resolution_time_hours for c in resolved) / len(resolved)

    def get_automation_metrics(self) -> Dict[str, object]:
        total = len(self._cases)
        resolved = sum(1 for c in self._cases.values() if not c.is_open)
        return {
            "total_cases": total,
            "open_cases": sum(1 for c in self._cases.values() if c.is_open),
            "resolved_cases": resolved,
            "escalated_cases": sum(1 for c in self._cases.values() if c.status == CaseStatus.ESCALATED),
            "resolution_rate_pct": round((resolved / total * 100) if total else 0, 1),
        }
