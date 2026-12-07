
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from members.models import Member
from properties.models import Property, MembershipAssignment
from assessments.models import Assessment, AssessmentCategory

from payments.models import (
    AccountLedgerEntry,
    FinancialAdjustment,
)

from payments.ledger_services import (
    post_assessment_charge,
    post_financial_adjustment,
)

from payments.transaction_services import record_cash_payment

from payments.adjustment_services import (
    create_financial_adjustment,
    approve_financial_adjustment,
    reject_financial_adjustment,
    complete_government_refund,
)


class FinancialAdjustmentWorkflowTests(TestCase):

    def setUp(self):

        User = get_user_model()
        today = timezone.localdate()

        self.president = User.objects.create_user(
            username='adjustment_test_president',
            password='test-password-123',
            is_staff=True,
            role='PRESIDENT',
        )

        self.officer = User.objects.create_user(
            username='adjustment_test_officer',
            password='test-password-123',
            is_staff=True,
            role='OFFICER',
        )

        self.member = Member.objects.create(
            first_name='Demo',
            last_name='Adjustment Awardee',
            email='adjustment.test@example.test',
            status='ACTIVE',
        )

        self.property = Property.objects.create(
            block_number='ADJ-TEST',
            lot_number='001',
            address='TEST DATA ONLY',
            occupancy_status='OCCUPIED',
            title_status='TITLED',
            title_date=today,
        )

        self.assignment = MembershipAssignment.objects.create(
            member=self.member,
            property=self.property,
            relationship='AWARDEE',
            is_primary_contact=True,
            start_date=today,
        )

        self.category = AssessmentCategory.objects.create(
            code='registration-fee',
            name='Registration Fee',
            description='TEST DATA ONLY',
            default_amount=Decimal('1000.00'),
            frequency='ONE_TIME',
            is_active=True,
        )

        self.assessment = Assessment.objects.create(
            property=self.property,
            category=self.category,
            amount=Decimal('1000.00'),
            description='TEST DATA - Registration Fee',
            due_date=today,
            status='VERIFIED',
            created_by=self.president,
            verified_by=self.president,
            verified_at=timezone.now(),
        )

        # Original assessment debit.
        post_assessment_charge(
            self.assessment,
            self.president,
        )

        # Original confirmed cash payment and collection credit.
        self.payment = record_cash_payment(
            payer=self.member,
            assessment=self.assessment,
            amount=Decimal('1000.00'),
            payment_date=today,
            received_by=self.president,
            reference_number='ADJ-TEST-PAYMENT-001',
            notes='TEST DATA ONLY',
        )

    def create_general_adjustment(self):

        return create_financial_adjustment(
            requested_by=self.president,
            property_obj=self.property,
            awardee=self.member,
            category=self.category,
            assessment=self.assessment,
            kind='GENERAL',
            entry_type='CREDIT',
            amount=Decimal('100.00'),
            effective_date=timezone.localdate(),
            reason='TEST DATA - Financial correction',
            authority_reference='ADJ-TEST-001',
        )

    def create_refund(self, amount):

        return create_financial_adjustment(
            requested_by=self.president,
            payment=self.payment,
            kind='REFUND',
            entry_type='DEBIT',
            amount=amount,
            effective_date=timezone.localdate(),
            reason='TEST DATA - City Government authorized refund',
            authority_reference='CITY-GOV-TEST-001',
        )

    # ==========================================
    # GENERAL ADJUSTMENT
    # ==========================================

    def test_general_adjustment_posts_only_after_approval(self):

        adjustment = self.create_general_adjustment()

        self.assertEqual(adjustment.status, 'PENDING')

        self.assertFalse(
            AccountLedgerEntry.objects.filter(
                adjustment=adjustment
            ).exists()
        )

        approved = approve_financial_adjustment(
            adjustment.pk,
            self.president,
        )

        self.assertEqual(approved.status, 'APPROVED')
        self.assertEqual(approved.approved_by, self.president)

        entry = AccountLedgerEntry.objects.get(
            adjustment=adjustment
        )

        self.assertEqual(entry.entry_type, 'CREDIT')
        self.assertEqual(entry.source_type, 'ADJUSTMENT')
        self.assertEqual(entry.amount, Decimal('100.00'))

    def test_approved_adjustment_cannot_be_posted_twice(self):

        adjustment = self.create_general_adjustment()

        approve_financial_adjustment(
            adjustment.pk,
            self.president,
        )

        first_entry = AccountLedgerEntry.objects.get(
            adjustment=adjustment
        )

        second_entry = post_financial_adjustment(
            adjustment,
            self.president,
        )

        self.assertEqual(first_entry.pk, second_entry.pk)

        self.assertEqual(
            AccountLedgerEntry.objects.filter(
                adjustment=adjustment
            ).count(),
            1,
        )

    # ==========================================
    # REJECTION
    # ==========================================

    def test_rejected_adjustment_does_not_post_to_ledger(self):

        adjustment = self.create_general_adjustment()

        rejected = reject_financial_adjustment(
            adjustment.pk,
            self.president,
            'TEST DATA - Supporting document is insufficient.',
        )

        self.assertEqual(rejected.status, 'REJECTED')
        self.assertEqual(rejected.rejected_by, self.president)
        self.assertTrue(rejected.rejected_at)

        self.assertEqual(
            rejected.rejection_reason,
            'TEST DATA - Supporting document is insufficient.',
        )

        self.assertFalse(
            AccountLedgerEntry.objects.filter(
                adjustment=adjustment
            ).exists()
        )

    def test_adjustment_cannot_be_rejected_without_reason(self):

        adjustment = self.create_general_adjustment()

        with self.assertRaises(ValidationError):

            reject_financial_adjustment(
                adjustment.pk,
                self.president,
                '',
            )

        adjustment.refresh_from_db()

        self.assertEqual(adjustment.status, 'PENDING')

    # ==========================================
    # GOVERNMENT REFUNDS
    # ==========================================

    def test_refund_is_not_posted_when_created_or_approved(self):

        refund = self.create_refund(
            Decimal('200.00')
        )

        self.assertEqual(refund.status, 'PENDING')

        approve_financial_adjustment(
            refund.pk,
            self.president,
        )

        refund.refresh_from_db()

        self.assertEqual(refund.status, 'APPROVED')

        self.assertFalse(
            AccountLedgerEntry.objects.filter(
                adjustment=refund
            ).exists()
        )

    def test_refund_posts_only_after_actual_completion(self):

        refund = self.create_refund(
            Decimal('200.00')
        )

        approve_financial_adjustment(
            refund.pk,
            self.president,
        )

        completed = complete_government_refund(
            refund.pk,
            self.president,
            'CITY-PAYOUT-TEST-001',
        )

        self.assertEqual(completed.status, 'COMPLETED')
        self.assertEqual(completed.completed_by, self.president)
        self.assertTrue(completed.completed_at)

        self.assertEqual(
            completed.completion_reference,
            'CITY-PAYOUT-TEST-001',
        )

        entry = AccountLedgerEntry.objects.get(
            adjustment=refund
        )

        self.assertEqual(entry.source_type, 'REFUND')
        self.assertEqual(entry.entry_type, 'DEBIT')
        self.assertEqual(entry.amount, Decimal('200.00'))

        self.assertEqual(
            entry.reference,
            'CITY-PAYOUT-TEST-001',
        )

    def test_refund_cannot_exceed_original_payment(self):

        self.create_refund(
            Decimal('700.00')
        )

        with self.assertRaises(ValidationError):

            self.create_refund(
                Decimal('400.00')
            )

    def test_approved_refund_cannot_be_completed_twice(self):

        refund = self.create_refund(
            Decimal('200.00')
        )

        approve_financial_adjustment(
            refund.pk,
            self.president,
        )

        complete_government_refund(
            refund.pk,
            self.president,
            'CITY-PAYOUT-TEST-002',
        )

        with self.assertRaises(ValidationError):

            complete_government_refund(
                refund.pk,
                self.president,
                'CITY-PAYOUT-TEST-003',
            )

        self.assertEqual(
            AccountLedgerEntry.objects.filter(
                adjustment=refund
            ).count(),
            1,
        )

    # ==========================================
    # PERMISSIONS
    # ==========================================

    def test_regular_officer_cannot_approve_adjustment(self):

        adjustment = self.create_general_adjustment()

        with self.assertRaises(ValidationError):

            approve_financial_adjustment(
                adjustment.pk,
                self.officer,
            )

        adjustment.refresh_from_db()

        self.assertEqual(adjustment.status, 'PENDING')

    def test_regular_officer_cannot_complete_refund(self):

        refund = self.create_refund(
            Decimal('200.00')
        )

        approve_financial_adjustment(
            refund.pk,
            self.president,
        )

        with self.assertRaises(ValidationError):

            complete_government_refund(
                refund.pk,
                self.officer,
                'CITY-PAYOUT-INVALID',
            )

        refund.refresh_from_db()

        self.assertEqual(refund.status, 'APPROVED')
