"""Tests for Salesforce Platform Automation Engine."""
import pytest
from platform_framework.automation_engine import (
    AutomationStatus,
    FlowDefinition,
    FlowElement,
    FlowElementType,
    FlowTriggerType,
    SalesforceAutomationEngine,
    ValidationRule,
)


def make_flow(
    flow_id="F001",
    trigger=FlowTriggerType.RECORD_AFTER_SAVE,
    sobject="Case",
    status=AutomationStatus.ACTIVE,
) -> FlowDefinition:
    return FlowDefinition(
        flow_id=flow_id,
        name=f"Flow {flow_id}",
        trigger_type=trigger,
        sobject_api_name=sobject,
        status=status,
    )


def make_vr(
    rule_id="VR001",
    sobject="Case",
    condition='ISBLANK(Subject)',
    message="Subject is required",
) -> ValidationRule:
    return ValidationRule(
        rule_id=rule_id,
        name=f"Rule {rule_id}",
        sobject_api_name=sobject,
        error_condition=condition,
        error_message=message,
    )


# --- FlowDefinition ---

class TestFlowDefinition:
    def test_initial_active(self):
        flow = make_flow()
        assert flow.is_active is True

    def test_deactivate(self):
        flow = make_flow()
        flow.deactivate()
        assert flow.is_active is False

    def test_activate(self):
        flow = make_flow(status=AutomationStatus.INACTIVE)
        flow.activate()
        assert flow.is_active is True

    def test_add_element(self):
        flow = make_flow()
        elem = FlowElement(FlowElementType.DECISION, "CheckPriority")
        flow.add_element(elem)
        assert flow.element_count == 1

    def test_get_elements_by_type(self):
        flow = make_flow()
        flow.add_element(FlowElement(FlowElementType.DECISION, "D1"))
        flow.add_element(FlowElement(FlowElementType.ASSIGNMENT, "A1"))
        flow.add_element(FlowElement(FlowElementType.DECISION, "D2"))
        decisions = flow.get_elements_by_type(FlowElementType.DECISION)
        assert len(decisions) == 2

    def test_element_descriptor(self):
        elem = FlowElement(FlowElementType.ASSIGNMENT, "SetStatus", config={"field": "Status", "value": "New"})
        desc = elem.to_descriptor()
        assert desc["type"] == "assignment"
        assert desc["name"] == "SetStatus"


# --- ValidationRule ---

class TestValidationRule:
    def test_isblank_fires_when_empty(self):
        vr = make_vr(condition='ISBLANK(Subject)', message="Subject required")
        error = vr.evaluate({"Subject": ""})
        assert error == "Subject required"

    def test_isblank_no_fire_when_populated(self):
        vr = make_vr(condition='ISBLANK(Subject)')
        error = vr.evaluate({"Subject": "Test Case"})
        assert error is None

    def test_not_isblank_fires_when_populated(self):
        vr = make_vr(condition='NOT(ISBLANK(Closed_Reason__c))', message="Cannot set reason on open case")
        error = vr.evaluate({"Closed_Reason__c": "Resolved"})
        assert error is not None

    def test_not_isblank_no_fire_when_empty(self):
        vr = make_vr(condition='NOT(ISBLANK(Closed_Reason__c))')
        error = vr.evaluate({"Closed_Reason__c": ""})
        assert error is None

    def test_equals_fires_on_match(self):
        vr = make_vr(condition='Status == "Closed"', message="Cannot reopen closed case")
        error = vr.evaluate({"Status": "Closed"})
        assert error is not None

    def test_equals_no_fire_no_match(self):
        vr = make_vr(condition='Status == "Closed"')
        error = vr.evaluate({"Status": "New"})
        assert error is None

    def test_not_equals_fires(self):
        vr = make_vr(condition='Priority != "High"', message="Must be high priority")
        error = vr.evaluate({"Priority": "Low"})
        assert error is not None

    def test_inactive_rule_never_fires(self):
        vr = make_vr(condition='ISBLANK(Subject)')
        vr.active = False
        error = vr.evaluate({"Subject": ""})
        assert error is None


# --- SalesforceAutomationEngine ---

class TestSalesforceAutomationEngine:
    def setup_method(self):
        self.engine = SalesforceAutomationEngine()

    def test_register_and_get_flow(self):
        flow = make_flow("F001")
        self.engine.register_flow(flow)
        assert self.engine.get_flow("F001") is flow

    def test_missing_flow_raises(self):
        with pytest.raises(KeyError):
            self.engine.get_flow("ghost")

    def test_get_active_flows_for_object(self):
        f1 = make_flow("F1", sobject="Case")
        f2 = make_flow("F2", sobject="Case", status=AutomationStatus.INACTIVE)
        f3 = make_flow("F3", sobject="Account")
        self.engine.register_flow(f1)
        self.engine.register_flow(f2)
        self.engine.register_flow(f3)
        active = self.engine.get_active_flows_for_object("Case")
        assert len(active) == 1
        assert active[0].flow_id == "F1"

    def test_get_flows_by_trigger(self):
        f1 = make_flow("F1", trigger=FlowTriggerType.RECORD_AFTER_SAVE)
        f2 = make_flow("F2", trigger=FlowTriggerType.SCHEDULED)
        self.engine.register_flow(f1)
        self.engine.register_flow(f2)
        after_save = self.engine.get_flows_by_trigger(FlowTriggerType.RECORD_AFTER_SAVE)
        assert len(after_save) == 1

    def test_register_validation_rule(self):
        vr = make_vr("VR1", "Case")
        self.engine.register_validation_rule(vr)
        # Should appear in inventory
        inv = self.engine.get_automation_inventory()
        assert inv["total_validation_rules"] == 1

    def test_run_validation_no_errors(self):
        vr = make_vr("VR1", "Case", 'ISBLANK(Subject)', "Subject required")
        self.engine.register_validation_rule(vr)
        errors = self.engine.run_validation("Case", {"Subject": "Test Issue"})
        assert errors == []

    def test_run_validation_fires_error(self):
        vr = make_vr("VR1", "Case", 'ISBLANK(Subject)', "Subject required")
        self.engine.register_validation_rule(vr)
        errors = self.engine.run_validation("Case", {"Subject": ""})
        assert len(errors) == 1
        assert "Subject required" in errors

    def test_run_validation_multiple_rules(self):
        vr1 = make_vr("VR1", "Case", 'ISBLANK(Subject)', "Subject required")
        vr2 = make_vr("VR2", "Case", 'ISBLANK(AccountId)', "Account required")
        self.engine.register_validation_rule(vr1)
        self.engine.register_validation_rule(vr2)
        errors = self.engine.run_validation("Case", {"Subject": "", "AccountId": ""})
        assert len(errors) == 2

    def test_run_validation_different_object_no_errors(self):
        vr = make_vr("VR1", "Case", 'ISBLANK(Subject)')
        self.engine.register_validation_rule(vr)
        errors = self.engine.run_validation("Account", {"Subject": ""})
        assert errors == []

    def test_automation_inventory(self):
        f1 = make_flow("F1")
        f1.add_element(FlowElement(FlowElementType.DECISION, "D1"))
        f2 = make_flow("F2", status=AutomationStatus.INACTIVE)
        self.engine.register_flow(f1)
        self.engine.register_flow(f2)
        vr = make_vr()
        self.engine.register_validation_rule(vr)
        inv = self.engine.get_automation_inventory()
        assert inv["total_flows"] == 2
        assert inv["active_flows"] == 1
        assert inv["inactive_flows"] == 1
        assert inv["total_validation_rules"] == 1
        assert inv["total_flow_elements"] == 1
