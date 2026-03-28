"""
Financial Services Cloud Household & Relationship Model
Models FSC household grouping, client-account relationships, referral management,
and financial account visibility — core FSC data model patterns.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class RelationshipRole(Enum):
    PRIMARY = "primary"
    JOINT = "joint"
    BENEFICIARY = "beneficiary"
    TRUSTEE = "trustee"
    POWER_OF_ATTORNEY = "power_of_attorney"
    DEPENDENT = "dependent"


class FinancialAccountType(Enum):
    CHECKING = "checking"
    SAVINGS = "savings"
    INVESTMENT = "investment"
    RETIREMENT = "retirement"
    MORTGAGE = "mortgage"
    INSURANCE = "insurance"
    TRUST = "trust"


class ReferralStatus(Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    DECLINED = "declined"


@dataclass
class FinancialAccount:
    account_id: str
    account_type: FinancialAccountType
    balance: float = 0.0
    currency: str = "GBP"
    institution: str = ""
    managed: bool = True  # FSC-managed vs external

    @property
    def is_asset(self) -> bool:
        return self.account_type in (
            FinancialAccountType.CHECKING,
            FinancialAccountType.SAVINGS,
            FinancialAccountType.INVESTMENT,
            FinancialAccountType.RETIREMENT,
            FinancialAccountType.TRUST,
        )

    @property
    def is_liability(self) -> bool:
        return self.account_type == FinancialAccountType.MORTGAGE


@dataclass
class FSCContact:
    contact_id: str
    first_name: str
    last_name: str
    email: str = ""
    phone: str = ""
    financial_accounts: List[FinancialAccount] = field(default_factory=list)

    def add_financial_account(self, account: FinancialAccount) -> None:
        self.financial_accounts.append(account)

    @property
    def total_assets(self) -> float:
        return sum(a.balance for a in self.financial_accounts if a.is_asset)

    @property
    def total_liabilities(self) -> float:
        return sum(a.balance for a in self.financial_accounts if a.is_liability)

    @property
    def net_worth(self) -> float:
        return self.total_assets - self.total_liabilities

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


@dataclass
class HouseholdMember:
    contact: FSCContact
    role: RelationshipRole
    primary: bool = False


@dataclass
class FSCHousehold:
    household_id: str
    name: str
    members: List[HouseholdMember] = field(default_factory=list)
    assigned_advisor: str = ""

    def add_member(self, contact: FSCContact, role: RelationshipRole, primary: bool = False) -> None:
        if primary:
            # Only one primary allowed
            for m in self.members:
                m.primary = False
        self.members.append(HouseholdMember(contact=contact, role=role, primary=primary))

    def get_primary_contact(self) -> Optional[FSCContact]:
        for m in self.members:
            if m.primary:
                return m.contact
        return self.members[0].contact if self.members else None

    def get_members_by_role(self, role: RelationshipRole) -> List[FSCContact]:
        return [m.contact for m in self.members if m.role == role]

    @property
    def total_household_assets(self) -> float:
        return sum(m.contact.total_assets for m in self.members)

    @property
    def total_household_net_worth(self) -> float:
        return sum(m.contact.net_worth for m in self.members)

    @property
    def member_count(self) -> int:
        return len(self.members)

    @property
    def all_financial_accounts(self) -> List[FinancialAccount]:
        accounts = []
        for m in self.members:
            accounts.extend(m.contact.financial_accounts)
        return accounts


@dataclass
class Referral:
    referral_id: str
    referring_contact_id: str
    referred_contact_name: str
    product_interest: str
    status: ReferralStatus = ReferralStatus.NEW
    notes: str = ""
    assigned_advisor: str = ""

    def qualify(self, advisor: str) -> None:
        if self.status not in (ReferralStatus.NEW, ReferralStatus.CONTACTED):
            raise ValueError(f"Cannot qualify referral in status '{self.status.value}'")
        self.status = ReferralStatus.QUALIFIED
        self.assigned_advisor = advisor

    def convert(self) -> None:
        if self.status != ReferralStatus.QUALIFIED:
            raise ValueError("Referral must be qualified before conversion")
        self.status = ReferralStatus.CONVERTED

    def decline(self) -> None:
        self.status = ReferralStatus.DECLINED

    @property
    def is_active(self) -> bool:
        return self.status not in (ReferralStatus.CONVERTED, ReferralStatus.DECLINED)


class FSCHouseholdManager:
    """
    Manages FSC household groups, contact relationships, financial account
    visibility, and referral workflows — core Financial Services Cloud patterns.
    """

    def __init__(self):
        self._households: Dict[str, FSCHousehold] = {}
        self._contacts: Dict[str, FSCContact] = {}
        self._referrals: Dict[str, Referral] = {}

    def register_contact(self, contact: FSCContact) -> None:
        self._contacts[contact.contact_id] = contact

    def get_contact(self, contact_id: str) -> FSCContact:
        if contact_id not in self._contacts:
            raise KeyError(f"Contact '{contact_id}' not found")
        return self._contacts[contact_id]

    def create_household(self, household: FSCHousehold) -> None:
        self._households[household.household_id] = household

    def get_household(self, household_id: str) -> FSCHousehold:
        if household_id not in self._households:
            raise KeyError(f"Household '{household_id}' not found")
        return self._households[household_id]

    def register_referral(self, referral: Referral) -> None:
        self._referrals[referral.referral_id] = referral

    def get_referral(self, referral_id: str) -> Referral:
        if referral_id not in self._referrals:
            raise KeyError(f"Referral '{referral_id}' not found")
        return self._referrals[referral_id]

    def get_household_for_contact(self, contact_id: str) -> Optional[FSCHousehold]:
        for hh in self._households.values():
            if any(m.contact.contact_id == contact_id for m in hh.members):
                return hh
        return None

    def get_top_households_by_assets(self, n: int = 5) -> List[FSCHousehold]:
        sorted_hh = sorted(
            self._households.values(),
            key=lambda h: h.total_household_assets,
            reverse=True,
        )
        return sorted_hh[:n]

    def get_active_referrals(self) -> List[Referral]:
        return [r for r in self._referrals.values() if r.is_active]

    def referral_conversion_rate(self) -> float:
        if not self._referrals:
            return 0.0
        converted = sum(1 for r in self._referrals.values() if r.status == ReferralStatus.CONVERTED)
        return converted / len(self._referrals)
