# Salesforce FSC & Service Cloud POC

Python implementation demonstrating senior Salesforce platform development capabilities:
Financial Services Cloud household/relationship modelling, Service Cloud omni-channel
case automation, and scalable platform automation frameworks.

Built to mirror the senior Salesforce development capabilities required for the La Fosse
Senior Salesforce Developer role at a Commerce & Industry client (wealth management/luxury retail).

## Modules

| Module | Salesforce Equivalent | Capabilities |
|--------|----------------------|--------------|
| `fsc/household_model.py` | Financial Services Cloud | Household grouping, relationship roles, financial account visibility, net worth, referral management |
| `service_cloud/case_automation.py` | Service Cloud | Omni-channel routing, entitlements, SLA milestones, case lifecycle, automation metrics |
| `platform_framework/automation_engine.py` | Flow Builder + Validation Rules | Configurable automation flows, ISBLANK/equality validation rules, activation lifecycle |

## Quick Start

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Test Coverage

```
tests/test_fsc_household.py         — 30 tests (FSCHouseholdManager, FSCHousehold, Referral lifecycle)
tests/test_service_cloud.py         — 31 tests (ServiceCloudAutomation, OmniChannelRouter, Entitlement)
tests/test_platform_framework.py    — 22 tests (SalesforceAutomationEngine, FlowDefinition, ValidationRule)
```

## Key Patterns

### FSC Household Modelling (Wealth Management)
```python
from fsc.household_model import FSCHouseholdManager, FSCHousehold, FSCContact, FinancialAccount, FinancialAccountType, RelationshipRole

mgr = FSCHouseholdManager()
client = FSCContact("C001", "James", "Whitmore")
client.add_financial_account(FinancialAccount("A1", FinancialAccountType.INVESTMENT, 2_500_000.0))
mgr.register_contact(client)

household = FSCHousehold("HH001", "Whitmore Family", assigned_advisor="Senior Advisor")
household.add_member(client, RelationshipRole.PRIMARY, primary=True)
mgr.create_household(household)

print(f"Household net worth: £{household.total_household_net_worth:,.0f}")  # £2,500,000
top = mgr.get_top_households_by_assets(5)
```

### Service Cloud Omni-Channel Routing
```python
from service_cloud.case_automation import ServiceCloudAutomation, RoutingRule, CasePriority, ChannelType, ServiceCase

sca = ServiceCloudAutomation()
sca.add_routing_rule(RoutingRule("R1", "P1 Phone", ChannelType.PHONE, CasePriority.P1_CRITICAL, "CRITICAL_QUEUE"))
sca.add_routing_rule(RoutingRule("R2", "P2 Email", ChannelType.EMAIL, CasePriority.P2_HIGH, "SUPPORT_QUEUE"))

case = ServiceCase("C001", "Account access issue", "ACC001", CasePriority.P1_CRITICAL, ChannelType.PHONE)
result = sca.create_case(case)
print(f"Routed to: {result.assigned_queue}")  # CRITICAL_QUEUE
```

### Flow Builder Automation
```python
from platform_framework.automation_engine import SalesforceAutomationEngine, FlowDefinition, FlowTriggerType, ValidationRule

engine = SalesforceAutomationEngine()
engine.register_validation_rule(ValidationRule(
    "VR001", "Subject Required", "Case",
    error_condition='ISBLANK(Subject)',
    error_message="Case subject is required",
))

errors = engine.run_validation("Case", {"Subject": ""})
print(errors)  # ["Case subject is required"]
```
