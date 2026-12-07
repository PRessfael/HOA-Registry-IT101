from datetime import date

from django.test import TestCase

from members.models import Member

from properties.models import (
    Property,
    MembershipAssignment,
    Occupant,
)


class AwardeeOccupancyTests(TestCase):

    def setUp(self):

        self.member = Member.objects.create(
            first_name='John',
            last_name='Test',
            email='john.occupancy@example.com',
            contact_number='09170000001',
            status='ACTIVE'
        )

        self.property = Property.objects.create(
            block_number='TEST',
            lot_number='001',
            occupancy_status='OCCUPIED',
            title_status='TITLED',
            title_date=date(2026, 1, 1),
            structure_type='CONCRETE',
            year_first_occupied=2020,
            year_constructed=2019,
            number_of_families=2
        )

        self.assignment = MembershipAssignment.objects.create(
            member=self.member,
            property=self.property,
            relationship='OWNER',
            is_primary_contact=True,
            start_date=date(2026, 1, 1)
        )

    def test_titled_property_is_eligible(self):

        self.assertTrue(
            self.property.is_assessment_eligible
        )

    def test_unverified_property_is_not_eligible(self):

        self.property.title_status = 'UNVERIFIED'

        self.assertFalse(
            self.property.is_assessment_eligible
        )

    def test_occupant_can_be_created(self):

        occupant = Occupant.objects.create(
            assignment=self.assignment,
            first_name='Maria',
            last_name='Test',
            relationship_to_awardee='Spouse',
            classification='Family Member',
            is_actual_occupant=True,
            is_family_member=True,
            can_pay_dues=True,
            start_date=date(2026, 1, 1)
        )

        self.assertTrue(occupant.is_current)
        self.assertTrue(occupant.can_pay_dues)

    def test_ended_occupant_is_preserved(self):

        occupant = Occupant.objects.create(
            assignment=self.assignment,
            first_name='Pedro',
            last_name='Test',
            relationship_to_awardee='Son',
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31)
        )

        self.assertFalse(occupant.is_current)

        self.assertTrue(
            Occupant.objects.filter(pk=occupant.pk).exists()
        )