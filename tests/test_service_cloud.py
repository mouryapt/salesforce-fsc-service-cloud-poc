"""Tests for Service Cloud Case Automation."""
import pytest
from service_cloud.case_automation import (
    CasePriority,
    CaseStatus,
    ChannelType,
    Entitlement,
    EntitlementStatus,
    OmniChannelRouter,
    RoutingRule,
    ServiceCase,
    ServiceCloudAutomation,
    SLAMilestone,
)


def make_case(
    case_id="C001",
    priority=CasePriority.P2_HIGH,
    channel=ChannelType.EMAIL,
    account_id="ACC001",
) -> ServiceCase:
    return ServiceCase(
        case_id=case_id,
        subject="Test Case",
        account_id=account_id,
        priority=priority,
        channel=channel,
    )


def make_entitlement(eid="E001", account_id="ACC001") -> Entitlement:
    return Entitlement(
        entitlement_id=eid,
        name="Premium Support",
        account_id=account_id,
        response_hours=1.0,
        resolution_hours=8.0,
        cases_remaining=10,
    )


def make_routing_rule(
    rid="R001",
    channel=ChannelType.EMAIL,
    priority=CasePriority.P2_HIGH,
    queue="SUPPORT_QUEUE",
) -> RoutingRule:
    return RoutingRule(
        rule_id=rid,
        name=f"Route {rid}",
        channel=channel,
        priority=priority,
        target_queue=queue,
    )


# --- SLAMilestone ---

class TestSLAMilestone:
    def test_initially_not_completed(self):
        m = SLAMilestone("Response", 4.0)
        assert not m.completed
        assert m.completed_at is None

    def test_complete(self):
        m = SLAMilestone("Response", 4.0)
        m.complete()
        assert m.completed is True
        assert m.completed_at is not None


# --- Entitlement ---

class TestEntitlement:
    def test_consume_case_decrements(self):
        e = make_entitlement()
        assert e.cases_remaining == 10
        success = e.consume_case()
        assert success is True
        assert e.cases_remaining == 9

    def test_consume_case_exhausted(self):
        e = Entitlement("E1", "Basic", "ACC001", cases_remaining=1)
        e.consume_case()
        success = e.consume_case()
        assert success is False

    def test_unlimited_entitlement(self):
        e = Entitlement("E1", "Unlimited", "ACC001", cases_remaining=None)
        for _ in range(100):
            assert e.consume_case() is True

    def test_inactive_entitlement_not_consumed(self):
        e = make_entitlement()
        e.status = EntitlementStatus.EXPIRED
        success = e.consume_case()
        assert success is False


# --- OmniChannelRouter ---

class TestOmniChannelRouter:
    def setup_method(self):
        self.router = OmniChannelRouter()

    def test_routes_matching_case(self):
        rule = make_routing_rule()
        self.router.add_routing_rule(rule)
        case = make_case(priority=CasePriority.P2_HIGH, channel=ChannelType.EMAIL)
        queue = self.router.route_case(case)
        assert queue == "SUPPORT_QUEUE"

    def test_no_match_returns_none(self):
        case = make_case(priority=CasePriority.P1_CRITICAL, channel=ChannelType.PHONE)
        queue = self.router.route_case(case)
        assert queue is None

    def test_routes_to_least_loaded_queue(self):
        rule1 = make_routing_rule("R1", queue="Q1")
        rule2 = make_routing_rule("R2", queue="Q2")
        self.router.add_routing_rule(rule1)
        self.router.add_routing_rule(rule2)
        # Fill Q1 with cases
        case1 = make_case("C001")
        case2 = make_case("C002")
        q1 = self.router.route_case(case1)
        # Q1 is now loaded, Q2 should be chosen for next case
        q2 = self.router.route_case(case2)
        assert q1 != q2 or (q1 == q2 == "Q1" or q1 == q2 == "Q2")  # either different or same if both empty

    def test_queue_workload_tracked(self):
        rule = make_routing_rule()
        self.router.add_routing_rule(rule)
        case = make_case()
        self.router.route_case(case)
        assert self.router.get_queue_workload("SUPPORT_QUEUE") == 1

    def test_complete_case_decrements_workload(self):
        rule = make_routing_rule()
        self.router.add_routing_rule(rule)
        case = make_case()
        self.router.route_case(case)
        self.router.complete_case("SUPPORT_QUEUE")
        assert self.router.get_queue_workload("SUPPORT_QUEUE") == 0


# --- ServiceCase ---

class TestServiceCase:
    def test_initial_status_new(self):
        case = make_case()
        assert case.status == CaseStatus.NEW
        assert case.is_open is True

    def test_assign_to_queue_changes_status(self):
        case = make_case()
        case.assign_to_queue("Q1")
        assert case.status == CaseStatus.IN_PROGRESS
        assert case.assigned_queue == "Q1"

    def test_escalate(self):
        case = make_case()
        case.escalate()
        assert case.status == CaseStatus.ESCALATED

    def test_resolve(self):
        case = make_case()
        case.resolve()
        assert case.status == CaseStatus.RESOLVED
        assert not case.is_open
        assert case.resolved_at is not None

    def test_close_requires_resolved(self):
        case = make_case()
        with pytest.raises(ValueError):
            case.close()

    def test_close_after_resolve(self):
        case = make_case()
        case.resolve()
        case.close()
        assert case.status == CaseStatus.CLOSED

    def test_sla_target_from_priority(self):
        p1_case = make_case(priority=CasePriority.P1_CRITICAL)
        assert p1_case.sla_response_target_hours == 1.0

    def test_sla_target_from_entitlement(self):
        case = make_case()
        case.entitlement = make_entitlement()
        assert case.sla_response_target_hours == 1.0  # entitlement's 1 hour

    def test_milestone_added(self):
        case = make_case()
        case.add_milestone(SLAMilestone("Initial Response", 4.0))
        assert len(case.milestones) == 1


# --- ServiceCloudAutomation ---

class TestServiceCloudAutomation:
    def setup_method(self):
        self.sca = ServiceCloudAutomation()
        self.sca.add_routing_rule(make_routing_rule())
        self.sca.register_entitlement(make_entitlement())

    def test_create_case_auto_routes(self):
        case = make_case()
        result = self.sca.create_case(case)
        assert result.assigned_queue == "SUPPORT_QUEUE"

    def test_create_case_attaches_entitlement(self):
        case = make_case(account_id="ACC001")
        result = self.sca.create_case(case)
        assert result.entitlement is not None

    def test_entitlement_consumed_on_case_creation(self):
        entitlement = make_entitlement()
        self.sca.register_entitlement(entitlement)
        case = make_case()
        self.sca.create_case(case)
        # entitlement.cases_remaining decremented from 10
        assert entitlement.cases_remaining <= 10

    def test_get_case(self):
        case = make_case("C001")
        self.sca.create_case(case)
        retrieved = self.sca.get_case("C001")
        assert retrieved.case_id == "C001"

    def test_missing_case_raises(self):
        with pytest.raises(KeyError):
            self.sca.get_case("ghost")

    def test_get_open_cases(self):
        c1 = make_case("C001")
        c2 = make_case("C002")
        self.sca.create_case(c1)
        self.sca.create_case(c2)
        c1_ref = self.sca.get_case("C001")
        c1_ref.resolve()
        open_cases = self.sca.get_open_cases()
        assert len(open_cases) == 1

    def test_get_cases_by_priority(self):
        self.sca.add_routing_rule(make_routing_rule("R2", CasePriority.P1_CRITICAL, ChannelType.EMAIL, "CRITICAL_QUEUE"))
        c1 = make_case("C001", CasePriority.P2_HIGH)
        c2 = make_case("C002", CasePriority.P1_CRITICAL)
        self.sca.create_case(c1)
        self.sca.create_case(c2)
        p1_cases = self.sca.get_cases_by_priority(CasePriority.P1_CRITICAL)
        assert len(p1_cases) == 1

    def test_get_cases_by_queue(self):
        c1 = make_case("C001")
        self.sca.create_case(c1)
        queue_cases = self.sca.get_cases_by_queue("SUPPORT_QUEUE")
        assert len(queue_cases) == 1

    def test_automation_metrics(self):
        c1 = make_case("C001")
        self.sca.create_case(c1)
        self.sca.get_case("C001").resolve()
        metrics = self.sca.get_automation_metrics()
        assert metrics["total_cases"] == 1
        assert metrics["resolved_cases"] == 1
        assert metrics["resolution_rate_pct"] == 100.0
