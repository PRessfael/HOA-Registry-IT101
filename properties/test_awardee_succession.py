from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from members.models import Member

from properties.models import (
    Property,
    MembershipAssignment,
    Occupant,
    AwardeeSuccession,
)

from properties.services import record_awardee_succession


class AwardeeSuccessionTests(TestCase):

    def setUp(self):

        User = get_user_model()

        self.president = User.objects.create_user(
            username='succession_president',
            password='test-password-123',
            is_staff=True,
            role='PRESIDENT'
        )

        self.officer = User.objects.create_user(
            username='succession_officer',
            password='test-password-123',
            is_staff=True,
            role='OFFICER'
        )

        self.original_awardee = Member.objects.create(
            first_name='John',
            last_name='Original',
            email='john.original@example.com',
            status='ACTIVE'
        )

        self.heir = Member.objects.create(
            first_name='Maria',
            last_name='Heir',
            email='maria.heir@example.com',
            status='ACTIVE'
        )

        self.property = Property.objects.create(
            block_number='TEST',
            lot_number='001',
            occupancy_status='OCCUPIED',
            title_status='TITLED'
        )

        self.previous_assignment = MembershipAssignment.objects.create(
            member=self.original_awardee,
            property=self.property,
            relationship='AWARDEE',
            is_primary_contact=True,
            start_date=date(2020, 1, 1)
        )

        self.occupant = Occupant.objects.create(
            assignment=self.previous_assignment,
            first_name='Pedro',
            last_name='Original',
            relationship_to_awardee='Son',
            is_family_member=True,
            is_actual_occupant=True,
            can_pay_dues=True,
            start_date=date(2020, 1, 1)
        )

    def test_president_can_record_succession(self):

        succession = record_awardee_succession(
            previous_assignment_id=self.previous_assignment.pk,
            successor_member=self.heir,
            effective_date=date(2026, 12, 5),
            recorded_by=self.president,
            document_reference='TEST-INHERITANCE-001',
            notes='TEST DATA'
        )

        self.previous_assignment.refresh_from_db()
        self.occupant.refresh_from_db()

        new_assignment = succession.successor_assignment

        self.assertEqual(
            self.previous_assignment.end_date,
            date(2026, 12, 4)
        )

        self.assertEqual(
            new_assignment.start_date,
            date(2026, 12, 5)
        )

        self.assertEqual(
            new_assignment.relationship,
            'AWARDEE'
        )

        self.assertEqual(
            self.occupant.end_date,
            date(2026, 12, 4)
        )

        self.assertTrue(
            Occupant.objects.filter(
                assignment=new_assignment,
                first_name='Pedro'
            ).exists()
        )

        self.assertEqual(
            AwardeeSuccession.objects.count(),
            1
        )

    def test_regular_officer_cannot_record_succession(self):

        with self.assertRaises(ValidationError):

            record_awardee_succession(
                previous_assignment_id=self.previous_assignment.pk,
                successor_member=self.heir,
                effective_date=date(2026, 12, 5),
                recorded_by=self.officer
            )

        self.previous_assignment.refresh_from_db()

        self.assertIsNone(
            self.previous_assignment.end_date
        )

    def test_successor_cannot_own_another_awarded_lot(self):

        another_property = Property.objects.create(
            block_number='TEST',
            lot_number='002',
            occupancy_status='OCCUPIED',
            title_status='TITLED'
        )

        MembershipAssignment.objects.create(
            member=self.heir,
            property=another_property,
            relationship='AWARDEE',
            is_primary_contact=True,
            start_date=date(2020, 1, 1)
        )

        with self.assertRaises(ValidationError):

            record_awardee_succession(
                previous_assignment_id=self.previous_assignment.pk,
                successor_member=self.heir,
                effective_date=date(2026, 12, 5),
                recorded_by=self.president
            )

    def test_successor_existing_household_assignment_is_ended(self):

        household_assignment = MembershipAssignment.objects.create(
            member=self.heir,
            property=self.property,
            relationship='HOUSEHOLD',
            is_primary_contact=False,
            start_date=date(2020, 1, 1)
        )

        record_awardee_succession(
            previous_assignment_id=self.previous_assignment.pk,
            successor_member=self.heir,
            effective_date=date(2026, 12, 5),
            recorded_by=self.president
        )

        household_assignment.refresh_from_db()

        self.assertEqual(
            household_assignment.end_date,
            date(2026, 12, 4)
        )