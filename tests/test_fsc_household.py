"""Tests for FSC Household & Relationship Model."""
import pytest
from fsc.household_model import (
    FSCContact,
    FSCHousehold,
    FSCHouseholdManager,
    FinancialAccount,
    FinancialAccountType,
    Referral,
    ReferralStatus,
    RelationshipRole,
)


def make_contact(cid="C001", first="John", last="Smith") -> FSCContact:
    return FSCContact(contact_id=cid, first_name=first, last_name=last, email=f"{cid}@test.com")


def make_account(aid="A001", account_type=FinancialAccountType.INVESTMENT, balance=100000.0) -> FinancialAccount:
    return FinancialAccount(account_id=aid, account_type=account_type, balance=balance)


# --- FinancialAccount ---

class TestFinancialAccount:
    def test_investment_is_asset(self):
        acc = make_account(account_type=FinancialAccountType.INVESTMENT)
        assert acc.is_asset is True
        assert acc.is_liability is False

    def test_mortgage_is_liability(self):
        acc = make_account(account_type=FinancialAccountType.MORTGAGE)
        assert acc.is_liability is True
        assert acc.is_asset is False

    def test_savings_is_asset(self):
        acc = make_account(account_type=FinancialAccountType.SAVINGS)
        assert acc.is_asset is True


# --- FSCContact ---

class TestFSCContact:
    def test_full_name(self):
        contact = make_contact(first="Jane", last="Doe")
        assert contact.full_name == "Jane Doe"

    def test_total_assets(self):
        contact = make_contact()
        contact.add_financial_account(make_account("A1", FinancialAccountType.INVESTMENT, 50000))
        contact.add_financial_account(make_account("A2", FinancialAccountType.SAVINGS, 25000))
        assert contact.total_assets == 75000.0

    def test_total_liabilities(self):
        contact = make_contact()
        contact.add_financial_account(make_account("M1", FinancialAccountType.MORTGAGE, 200000))
        assert contact.total_liabilities == 200000.0

    def test_net_worth(self):
        contact = make_contact()
        contact.add_financial_account(make_account("A1", FinancialAccountType.INVESTMENT, 300000))
        contact.add_financial_account(make_account("M1", FinancialAccountType.MORTGAGE, 150000))
        assert contact.net_worth == 150000.0

    def test_no_accounts_zero_net_worth(self):
        contact = make_contact()
        assert contact.net_worth == 0.0


# --- FSCHousehold ---

class TestFSCHousehold:
    def make_household(self) -> FSCHousehold:
        hh = FSCHousehold("HH001", "Smith Family")
        c1 = make_contact("C001", "John", "Smith")
        c2 = make_contact("C002", "Jane", "Smith")
        c1.add_financial_account(make_account("A1", FinancialAccountType.INVESTMENT, 500000))
        c2.add_financial_account(make_account("A2", FinancialAccountType.SAVINGS, 100000))
        hh.add_member(c1, RelationshipRole.PRIMARY, primary=True)
        hh.add_member(c2, RelationshipRole.JOINT)
        return hh

    def test_member_count(self):
        hh = self.make_household()
        assert hh.member_count == 2

    def test_primary_contact(self):
        hh = self.make_household()
        primary = hh.get_primary_contact()
        assert primary is not None
        assert primary.contact_id == "C001"

    def test_only_one_primary(self):
        hh = FSCHousehold("HH001", "Test")
        c1 = make_contact("C001")
        c2 = make_contact("C002")
        hh.add_member(c1, RelationshipRole.PRIMARY, primary=True)
        hh.add_member(c2, RelationshipRole.JOINT, primary=True)
        primaries = [m for m in hh.members if m.primary]
        assert len(primaries) == 1

    def test_total_household_assets(self):
        hh = self.make_household()
        assert hh.total_household_assets == 600000.0

    def test_total_household_net_worth(self):
        hh = self.make_household()
        assert hh.total_household_net_worth == 600000.0

    def test_get_members_by_role(self):
        hh = self.make_household()
        joints = hh.get_members_by_role(RelationshipRole.JOINT)
        assert len(joints) == 1
        assert joints[0].contact_id == "C002"

    def test_all_financial_accounts(self):
        hh = self.make_household()
        accounts = hh.all_financial_accounts
        assert len(accounts) == 2


# --- Referral ---

class TestReferral:
    def make_referral(self) -> Referral:
        return Referral("R001", "C001", "New Client", "Investment Portfolio")

    def test_initial_status_new(self):
        ref = self.make_referral()
        assert ref.status == ReferralStatus.NEW
        assert ref.is_active is True

    def test_qualify(self):
        ref = self.make_referral()
        ref.qualify("Advisor Smith")
        assert ref.status == ReferralStatus.QUALIFIED
        assert ref.assigned_advisor == "Advisor Smith"

    def test_cannot_qualify_declined(self):
        ref = self.make_referral()
        ref.decline()
        with pytest.raises(ValueError):
            ref.qualify("Advisor")

    def test_convert_requires_qualified(self):
        ref = self.make_referral()
        with pytest.raises(ValueError):
            ref.convert()

    def test_full_lifecycle(self):
        ref = self.make_referral()
        ref.qualify("Advisor")
        ref.convert()
        assert ref.status == ReferralStatus.CONVERTED
        assert not ref.is_active

    def test_decline(self):
        ref = self.make_referral()
        ref.decline()
        assert ref.status == ReferralStatus.DECLINED
        assert not ref.is_active


# --- FSCHouseholdManager ---

class TestFSCHouseholdManager:
    def setup_method(self):
        self.mgr = FSCHouseholdManager()

    def _setup_household(self) -> FSCHousehold:
        c = make_contact("C001")
        c.add_financial_account(make_account("A1", FinancialAccountType.INVESTMENT, 1000000))
        self.mgr.register_contact(c)
        hh = FSCHousehold("HH001", "Wealth Client")
        hh.add_member(c, RelationshipRole.PRIMARY, primary=True)
        self.mgr.create_household(hh)
        return hh

    def test_register_and_get_contact(self):
        c = make_contact("C001")
        self.mgr.register_contact(c)
        assert self.mgr.get_contact("C001") is c

    def test_missing_contact_raises(self):
        with pytest.raises(KeyError):
            self.mgr.get_contact("ghost")

    def test_create_and_get_household(self):
        hh = self._setup_household()
        assert self.mgr.get_household("HH001") is hh

    def test_missing_household_raises(self):
        with pytest.raises(KeyError):
            self.mgr.get_household("ghost")

    def test_get_household_for_contact(self):
        self._setup_household()
        hh = self.mgr.get_household_for_contact("C001")
        assert hh is not None
        assert hh.household_id == "HH001"

    def test_get_household_for_contact_not_found(self):
        result = self.mgr.get_household_for_contact("unknown")
        assert result is None

    def test_top_households_by_assets(self):
        for i in range(3):
            c = make_contact(f"C{i:03d}")
            c.add_financial_account(make_account(f"A{i}", FinancialAccountType.INVESTMENT, float((i + 1) * 100000)))
            self.mgr.register_contact(c)
            hh = FSCHousehold(f"HH{i:03d}", f"HH {i}")
            hh.add_member(c, RelationshipRole.PRIMARY)
            self.mgr.create_household(hh)
        top = self.mgr.get_top_households_by_assets(2)
        assert len(top) == 2
        assert top[0].total_household_assets >= top[1].total_household_assets

    def test_referral_conversion_rate(self):
        r1 = Referral("R001", "C001", "Client A", "ISA")
        r2 = Referral("R002", "C001", "Client B", "Pension")
        r1.qualify("Advisor")
        r1.convert()
        self.mgr.register_referral(r1)
        self.mgr.register_referral(r2)
        rate = self.mgr.referral_conversion_rate()
        assert abs(rate - 0.5) < 0.01

    def test_active_referrals(self):
        r1 = Referral("R001", "C001", "A", "ISA")
        r2 = Referral("R002", "C001", "B", "Pension")
        r2.decline()
        self.mgr.register_referral(r1)
        self.mgr.register_referral(r2)
        active = self.mgr.get_active_referrals()
        assert len(active) == 1
