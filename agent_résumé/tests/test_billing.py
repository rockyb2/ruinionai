import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from billing.exceptions import InsufficientCredits, MemberLimitReached
from billing.service import (
    consume_meeting_credits,
    ensure_member_capacity,
    provision_trial,
    release_meeting_credits,
    reserve_meeting_credits,
    usage_snapshot,
)
from database import Base
from models import Meeting, Organization, OrganizationMember, SubscriptionPlan, User


class BillingServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as db:
            db.add_all([
                SubscriptionPlan(id="free", code="FREE", name="Découverte", price_xof=0, included_minutes=40, max_members=1, billing_interval="once"),
                SubscriptionPlan(id="essential", code="ESSENTIAL", name="Essentiel", price_xof=5000, included_minutes=600, max_members=10, billing_interval="monthly"),
            ])
            organization = Organization(name="Test")
            user = User(email="owner@test.local", password_hash="x")
            db.add_all([organization, user])
            db.flush()
            db.add(OrganizationMember(organization_id=organization.id, user_id=user.id, role="owner", status="active"))
            provision_trial(db, organization.id)
            meeting = Meeting(organization_id=organization.id, created_by_user_id=user.id, title="Budget", audio_duration=120)
            db.add(meeting)
            db.commit()
            self.organization_id, self.meeting_id = organization.id, meeting.id

    def tearDown(self):
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_trial_is_unique_and_usage_is_computed(self):
        with Session(self.engine) as db:
            first = provision_trial(db, self.organization_id)
            second = provision_trial(db, self.organization_id)
            self.assertEqual(first.id, second.id)
            usage = usage_snapshot(db, self.organization_id)
            self.assertEqual(usage["available_seconds"], 2400)

    def test_reserve_consume_and_replay_are_idempotent(self):
        with Session(self.engine) as db:
            meeting = db.get(Meeting, self.meeting_id)
            self.assertEqual(reserve_meeting_credits(db, meeting, 120), 120)
            self.assertEqual(reserve_meeting_credits(db, meeting, 120), 120)
            self.assertEqual(consume_meeting_credits(db, meeting.id), 120)
            self.assertEqual(consume_meeting_credits(db, meeting.id), 120)
            db.commit()
            usage = usage_snapshot(db, self.organization_id)
            self.assertEqual(usage["consumed_seconds"], 120)
            self.assertEqual(usage["reserved_seconds"], 0)

    def test_release_allows_a_clean_retry(self):
        with Session(self.engine) as db:
            meeting = db.get(Meeting, self.meeting_id)
            reserve_meeting_credits(db, meeting, 120)
            self.assertEqual(release_meeting_credits(db, meeting.id), 120)
            self.assertEqual(reserve_meeting_credits(db, meeting, 120), 120)
            self.assertEqual(consume_meeting_credits(db, meeting.id), 120)
            db.commit()
            usage = usage_snapshot(db, self.organization_id)
            self.assertEqual(usage["consumed_seconds"], 120)
            self.assertEqual(usage["reserved_seconds"], 0)

    def test_insufficient_credit_and_member_limit(self):
        with Session(self.engine) as db:
            meeting = db.get(Meeting, self.meeting_id)
            with self.assertRaises(InsufficientCredits):
                reserve_meeting_credits(db, meeting, 2401)
            with self.assertRaises(MemberLimitReached):
                ensure_member_capacity(db, self.organization_id)


if __name__ == "__main__":
    unittest.main()
