"""
Salesforce Platform Automation Engine — models Flow Builder automation,
configurable business rules, and scalable framework patterns for enterprise
Salesforce platform delivery.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class FlowTriggerType(Enum):
    RECORD_BEFORE_SAVE = "record_before_save"
    RECORD_AFTER_SAVE = "record_after_save"
    SCHEDULED = "scheduled"
    PLATFORM_EVENT = "platform_event"
    SCREEN_FLOW = "screen_flow"
    AUTOLAUNCHED = "autolaunched"


class FlowElementType(Enum):
    ASSIGNMENT = "assignment"
    DECISION = "decision"
    LOOP = "loop"
    GET_RECORDS = "get_records"
    UPDATE_RECORDS = "update_records"
    CREATE_RECORDS = "create_records"
    DELETE_RECORDS = "delete_records"
    SUBFLOW = "subflow"
    ACTION_CALL = "action_call"
    SCREEN = "screen"


class AutomationStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DRAFT = "draft"


@dataclass
class FlowElement:
    element_type: FlowElementType
    name: str
    config: Dict[str, Any] = field(default_factory=dict)

    def to_descriptor(self) -> Dict[str, Any]:
        return {
            "type": self.element_type.value,
            "name": self.name,
            "config": self.config,
        }


@dataclass
class FlowDefinition:
    flow_id: str
    name: str
    trigger_type: FlowTriggerType
    sobject_api_name: str = ""
    status: AutomationStatus = AutomationStatus.ACTIVE
    elements: List[FlowElement] = field(default_factory=list)
    description: str = ""

    def add_element(self, element: FlowElement) -> None:
        self.elements.append(element)

    def activate(self) -> None:
        self.status = AutomationStatus.ACTIVE

    def deactivate(self) -> None:
        self.status = AutomationStatus.INACTIVE

    @property
    def is_active(self) -> bool:
        return self.status == AutomationStatus.ACTIVE

    @property
    def element_count(self) -> int:
        return len(self.elements)

    def get_elements_by_type(self, element_type: FlowElementType) -> List[FlowElement]:
        return [e for e in self.elements if e.element_type == element_type]


@dataclass
class ValidationRule:
    rule_id: str
    name: str
    sobject_api_name: str
    error_condition: str  # expression that evaluates to True when invalid
    error_message: str
    active: bool = True
    field_api_name: Optional[str] = None  # None = page-level error

    def evaluate(self, record_fields: Dict[str, Any]) -> Optional[str]:
        """
        Simple expression evaluator for validation rules.
        Supports: field == value, field != value, ISBLANK(field), NOT(ISBLANK(field))
        Returns error message if rule fires, else None.
        """
        if not self.active:
            return None
        expr = self.error_condition.strip()

        # ISBLANK(field)
        if expr.startswith("ISBLANK(") and expr.endswith(")"):
            field_name = expr[8:-1].strip()
            value = record_fields.get(field_name)
            fires = value is None or value == ""
            return self.error_message if fires else None

        # NOT(ISBLANK(field))
        if expr.startswith("NOT(ISBLANK(") and expr.endswith("))"):
            field_name = expr[12:-2].strip()
            value = record_fields.get(field_name)
            fires = value is not None and value != ""
            return self.error_message if fires else None

        # field == "value" or field != "value"
        if "==" in expr:
            parts = [p.strip().strip('"') for p in expr.split("==")]
            if len(parts) == 2:
                lhs = record_fields.get(parts[0], "")
                fires = str(lhs) == parts[1]
                return self.error_message if fires else None

        if "!=" in expr:
            parts = [p.strip().strip('"') for p in expr.split("!=")]
            if len(parts) == 2:
                lhs = record_fields.get(parts[0], "")
                fires = str(lhs) != parts[1]
                return self.error_message if fires else None

        return None


class SalesforceAutomationEngine:
    """
    Platform automation engine modelling Salesforce Flow Builder + validation rules.
    Enables configurable business automation without code — the scalable framework
    pattern for enterprise Salesforce platform development.
    """

    def __init__(self):
        self._flows: Dict[str, FlowDefinition] = {}
        self._validation_rules: Dict[str, List[ValidationRule]] = {}

    # --- Flow management ---

    def register_flow(self, flow: FlowDefinition) -> None:
        self._flows[flow.flow_id] = flow

    def get_flow(self, flow_id: str) -> FlowDefinition:
        if flow_id not in self._flows:
            raise KeyError(f"Flow '{flow_id}' not found")
        return self._flows[flow_id]

    def get_active_flows_for_object(self, sobject_api_name: str) -> List[FlowDefinition]:
        return [
            f for f in self._flows.values()
            if f.sobject_api_name == sobject_api_name and f.is_active
        ]

    def get_flows_by_trigger(self, trigger_type: FlowTriggerType) -> List[FlowDefinition]:
        return [f for f in self._flows.values() if f.trigger_type == trigger_type]

    # --- Validation rules ---

    def register_validation_rule(self, rule: ValidationRule) -> None:
        obj = rule.sobject_api_name
        self._validation_rules.setdefault(obj, []).append(rule)

    def run_validation(
        self,
        sobject_api_name: str,
        record_fields: Dict[str, Any],
    ) -> List[str]:
        """Run all active validation rules for an SObject. Returns list of error messages."""
        rules = self._validation_rules.get(sobject_api_name, [])
        errors = []
        for rule in rules:
            if rule.active:
                error = rule.evaluate(record_fields)
                if error:
                    errors.append(error)
        return errors

    # --- Metrics ---

    @property
    def total_flows(self) -> int:
        return len(self._flows)

    @property
    def active_flows(self) -> int:
        return sum(1 for f in self._flows.values() if f.is_active)

    def get_automation_inventory(self) -> Dict[str, int]:
        return {
            "total_flows": self.total_flows,
            "active_flows": self.active_flows,
            "inactive_flows": self.total_flows - self.active_flows,
            "total_validation_rules": sum(len(v) for v in self._validation_rules.values()),
            "total_flow_elements": sum(f.element_count for f in self._flows.values()),
        }
