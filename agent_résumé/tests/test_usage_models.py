import unittest
from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import Base
from models import Meeting, Organization, OrganizationUsageRecord
from schema import OrganizationUsageRecordRead, OrganizationUsageSummaryRead


class OrganizationUsageRecordTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)

    def tearDown(self):
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def create_meeting(self, db):
        organization = Organization(name="Organisation de test")
        db.add(organization)
        db.flush()
        meeting = Meeting(organization_id=organization.id, title="Réunion test")
        db.add(meeting)
        db.flush()
        return organization, meeting

    def test_usage_record_is_linked_and_serializable(self):
        with Session(self.engine) as db:
            organization, meeting = self.create_meeting(db)
            record = OrganizationUsageRecord(
                organization_id=organization.id,
                meeting_id=meeting.id,
                operation_key=f"meeting:{meeting.id}:v1",
                measured_seconds=125,
                billable_seconds=125,
            )
            db.add(record)
            db.commit()
            db.refresh(record)

            payload = OrganizationUsageRecordRead.model_validate(record)
            self.assertEqual(payload.organization_id, organization.id)
            self.assertEqual(payload.meeting_id, meeting.id)
            self.assertEqual(payload.measured_seconds, 125)
            self.assertEqual(payload.status, "recorded")

            summary = OrganizationUsageSummaryRead(
                organization_id=organization.id,
                measured_seconds=125,
                billable_seconds=125,
                recorded_meetings=1,
                voided_records=0,
                records=[payload],
            )
            self.assertEqual(summary.billable_seconds, 125)

    def test_one_usage_record_per_meeting(self):
        with Session(self.engine) as db:
            organization, meeting = self.create_meeting(db)
            db.add_all(
                [
                    OrganizationUsageRecord(
                        organization_id=organization.id,
                        meeting_id=meeting.id,
                        operation_key="first-operation",
                        measured_seconds=60,
                        billable_seconds=60,
                    ),
                    OrganizationUsageRecord(
                        organization_id=organization.id,
                        meeting_id=meeting.id,
                        operation_key="second-operation",
                        measured_seconds=60,
                        billable_seconds=60,
                    ),
                ]
            )
            with self.assertRaises(IntegrityError):
                db.commit()

    def test_voided_record_requires_a_void_date(self):
        with Session(self.engine) as db:
            organization, meeting = self.create_meeting(db)
            db.add(
                OrganizationUsageRecord(
                    organization_id=organization.id,
                    meeting_id=meeting.id,
                    operation_key="voided-without-date",
                    measured_seconds=60,
                    billable_seconds=0,
                    status="voided",
                )
            )
            with self.assertRaises(IntegrityError):
                db.commit()

        with Session(self.engine) as db:
            organization = db.query(Organization).first()
            meeting = db.query(Meeting).first()
            if organization is None or meeting is None:
                organization, meeting = self.create_meeting(db)
            db.add(
                OrganizationUsageRecord(
                    organization_id=organization.id,
                    meeting_id=meeting.id,
                    operation_key="properly-voided",
                    measured_seconds=60,
                    billable_seconds=0,
                    status="voided",
                    voided_at=datetime.utcnow(),
                )
            )
            db.commit()


if __name__ == "__main__":
    unittest.main()
