from calendar import monthrange
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from assessments.models import Assessment, AssessmentCategory
from members.models import Member
from payments.ledger_services import (
    post_assessment_charge,
    post_payment_collection,
)
from payments.models import AccountLedgerEntry, Payment, PaymentAllocation
from payments.services import get_assessment_balance
from properties.models import MembershipAssignment, Occupant, Property
from receipts.models import Receipt
from reports.financial_ledger_services import get_financial_ledger_report


from django.core.exceptions import ValidationError

from payments.models import FinancialAdjustment, AccountLedgerEntry

from payments.adjustment_services import (
    create_financial_adjustment,approve_financial_adjustment,
    reject_financial_adjustment, complete_government_refund,)

from payments.models import Payment

class FinancialWorkflowTests(APITestCase):
    """Acceptance tests for the revised full-cash payment workflow."""

    def setUp(self):
        User = get_user_model()

        self.president = User.objects.create_user(
            username='financial_test_president',
            password='test-password-123',
            is_staff=True,
            role='PRESIDENT',
        )

        self.client.force_authenticate(user=self.president)

        self.member = Member.objects.create(
            first_name='John',
            last_name='Test Awardee',
            email='john.test@example.com',
            contact_number='09170000001',
            address='TEST DATA',
            status='ACTIVE',
        )

        self.property = Property.objects.create(
            block_number='TEST',
            lot_number='001',
            address='TEST DATA',
            occupancy_status='OCCUPIED',
            title_status='TITLED',
            title_date=timezone.localdate(),
        )

        self.assignment = MembershipAssignment.objects.create(
            member=self.member,
            property=self.property,
            relationship='AWARDEE',
            is_primary_contact=True,
            start_date=timezone.localdate().replace(year=2020),
            notes='TEST DATA',
        )

        self.authorized_occupant = Occupant.objects.create(
            assignment=self.assignment,
            first_name='Maria',
            last_name='Test Awardee',
            relationship_to_awardee='Daughter',
            is_actual_occupant=True,
            is_family_member=True,
            can_pay_dues=True,
            start_date=self.assignment.start_date,
        )

        self.registration_category = AssessmentCategory.objects.create(
            code='registration-fee',
            name='Registration Fee',
            description='One-time registration fee',
            default_amount=Decimal('1000.00'),
            frequency='ONE_TIME',
            is_active=True,
        )

        self.monthly_category = AssessmentCategory.objects.create(
            code='monthly-dues',
            name='Monthly Dues',
            description='Monthly association dues',
            default_amount=Decimal('500.00'),
            frequency='MONTHLY',
            is_active=True,
        )

        # Create a verified registration assessment directly.
        # Assessment API creation and verification are tested separately
        # from the payment API.
        self.registration_assessment = self.create_verified_assessment(
            self.registration_category,
            'TEST DATA - Registration Fee',
        )

        self.assessment = self.registration_assessment

    def create_verified_assessment(self, category, description):
        """Create a verified assessment fixture and its debit ledger entry."""

        today = timezone.localdate()

        period_start = None
        period_end = None

        if category.frequency == 'MONTHLY':
            period_start = today.replace(day=1)

            last_day = monthrange(
                today.year,
                today.month,
            )[1]

            period_end = today.replace(day=last_day)

        assessment = Assessment.objects.create(
            property=self.property,
            category=category,
            amount=category.default_amount,
            description=description,
            period_start=period_start,
            period_end=period_end,
            due_date=today,
            status='VERIFIED',
            created_by=self.president,
            verified_by=self.president,
            verified_at=timezone.now(),
            verification_notes='TEST DATA - President approved',
        )

        # Create the assessment debit in the ledger.
        post_assessment_charge(
            assessment,
            self.president,
        )

        return assessment

    def payment_payload(self, assessment, amount, **extra):

        payload = {
            'payer': self.member.pk,
            'assessment': assessment.pk,
            'amount': str(amount),
            'payment_date': timezone.localdate().isoformat(),
            'reference_number': 'TEST-CASH-001',
            'notes': 'TEST DATA',
        }

        payload.update(extra)

        return payload

    def submit_payment(self, assessment, amount, **extra):

        return self.client.post(
            reverse('api-payments-list'),
            self.payment_payload(
                assessment,
                amount,
                **extra,
            ),
            format='json',
        )

    # ==================================================
    # OVERPAYMENT TEST
    # ==================================================

    def test_overpayment_is_rejected(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('1100.00'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
            response.data,
        )

        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(Receipt.objects.count(), 0)

    # ==================================================
    # PARTIAL PAYMENT TEST
    # ==================================================

    def test_partial_payment_is_rejected(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('500.00'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
            response.data,
        )

        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(Receipt.objects.count(), 0)

    # ==================================================
    # FULL CASH PAYMENT TEST
    # ==================================================

    def test_full_cash_payment_creates_allocation_receipt_and_ledger_entry(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('1000.00'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        payment = Payment.objects.get(
            pk=response.data['id']
        )

        allocation = PaymentAllocation.objects.get(
            payment=payment
        )

        receipt = Receipt.objects.get(
            payment=payment
        )

        ledger_entry = AccountLedgerEntry.objects.get(
            payment=payment
        )

        self.assertEqual(payment.status, 'CONFIRMED')
        self.assertEqual(payment.payment_method, 'CASH')

        self.assertEqual(
            allocation.assessment_id,
            self.assessment.pk,
        )

        self.assertEqual(
            allocation.amount,
            Decimal('1000.00'),
        )

        self.assertEqual(receipt.status, 'ISSUED')
        self.assertEqual(ledger_entry.entry_type, 'CREDIT')

        self.assertEqual(
            ledger_entry.amount,
            Decimal('1000.00'),
        )

        self.assertEqual(
            get_assessment_balance(self.assessment),
            Decimal('0.00'),
        )

        # Posting the same events again must not create duplicates.
        post_assessment_charge(
            self.assessment,
            self.president,
        )

        post_payment_collection(
            payment,
            self.president,
        )

        self.assertEqual(
            AccountLedgerEntry.objects.filter(
                assessment=self.assessment
            ).count(),
            2,
        )

        # Verify the financial report.
        report = get_financial_ledger_report(
            timezone.localdate(),
            timezone.localdate(),
        )

        self.assertEqual(
            len(report['rows']),
            1,
        )

        cells = report['rows'][0]['cells']

        self.assertEqual(cells[4], Decimal('0.00'))
        self.assertEqual(cells[5], Decimal('1000.00'))
        self.assertEqual(cells[6], Decimal('1000.00'))
        self.assertEqual(cells[9], Decimal('0.00'))

    # ==================================================
    # AUTHORIZED FAMILY MEMBER PAYMENT
    # ==================================================

    def test_authorized_family_member_can_pay_and_is_recorded(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('1000.00'),
            paid_by_occupant=self.authorized_occupant.pk,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        payment = Payment.objects.get(
            pk=response.data['id']
        )

        self.assertEqual(
            payment.paid_by_name,
            'Maria Test Awardee',
        )

        self.assertEqual(
            payment.paid_by_relationship,
            'Daughter',
        )

    # ==================================================
    # NON-CASH PAYMENT REJECTION
    # ==================================================

    def test_non_cash_payment_method_is_rejected(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('1000.00'),
            payment_method='GCASH',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
            response.data,
        )

        self.assertEqual(Payment.objects.count(), 0)

    # ==================================================
    # INVALID AWARDEE REJECTION
    # ==================================================

    def test_member_without_awardee_assignment_cannot_pay(self):

        unassigned_member = Member.objects.create(
            first_name='Peter',
            last_name='Unassigned',
            email='peter.unassigned@example.com',
            status='ACTIVE',
        )

        payload = self.payment_payload(
            self.assessment,
            Decimal('1000.00'),
        )

        payload['payer'] = unassigned_member.pk

        response = self.client.post(
            reverse('api-payments-list'),
            payload,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
            response.data,
        )

        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(Receipt.objects.count(), 0)

    # ==================================================
    # ACCESS CONTROL
    # ==================================================

    def test_regular_non_staff_user_cannot_access_payments_api(self):

        User = get_user_model()

        regular_user = User.objects.create_user(
            username='regular_test_user',
            password='test-password-123',
            is_staff=False,
            role='OFFICER',
        )

        self.client.force_authenticate(
            user=regular_user
        )

        response = self.client.get(
            reverse('api-payments-list')
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ==================================================
    # RECEIPT READ-ONLY TEST
    # ==================================================

    def test_receipt_api_is_read_only(self):

        response = self.submit_payment(
            self.assessment,
            Decimal('1000.00'),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data,
        )

        payment = Payment.objects.get(
            pk=response.data['id']
        )

        receipt = Receipt.objects.get(
            payment=payment
        )

        receipt_url = reverse(
            'api-receipts-detail',
            kwargs={
                'receipt_number': receipt.receipt_number
            },
        )

        self.assertEqual(
            self.client.get(receipt_url).status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            self.client.patch(
                receipt_url,
                {'payer_name': 'Changed Name'},
                format='json',
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        self.assertEqual(
            self.client.delete(receipt_url).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    # ==================================================
    # REGISTRATION FEE BEFORE MONTHLY DUES
    # ==================================================

    def test_monthly_dues_cannot_be_paid_before_registration_fee(self):

        monthly_assessment = self.create_verified_assessment(
            self.monthly_category,
            'TEST DATA - Monthly Dues',
        )

        blocked = self.submit_payment(
            monthly_assessment,
            Decimal('500.00'),
        )

        self.assertEqual(
            blocked.status_code,
            status.HTTP_400_BAD_REQUEST,
            blocked.data,
        )

        registration_payment = self.submit_payment(
            self.registration_assessment,
            Decimal('1000.00'),
        )

        self.assertEqual(
            registration_payment.status_code,
            status.HTTP_201_CREATED,
            registration_payment.data,
        )

        monthly_payment = self.submit_payment(
            monthly_assessment,
            Decimal('500.00'),
        )

        self.assertEqual(
            monthly_payment.status_code,
            status.HTTP_201_CREATED,
            monthly_payment.data,
        )

    # ==================================================
    # ASSESSMENT CANCELLATION
    # ==================================================

    def test_unpaid_verified_assessment_can_be_cancelled_and_reversed(self):

        assessment_id = self.assessment.pk

        response = self.client.post(
            reverse(
                'api-assessments-cancel',
                kwargs={'pk': assessment_id},
            ),
            {
                'reason': 'TEST DATA - duplicate assessment record',
                'cancellation_reference': 'TEST-CANCEL-001',
            },
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data,
        )

    # Retrieve a fresh database instance.
        cancelled_assessment = Assessment.objects.get(
            pk=assessment_id
        )

        self.assertEqual(
            cancelled_assessment.status,
            'CANCELLED',
        )

        self.assertEqual(
            get_assessment_balance(cancelled_assessment),
            Decimal('1000.00'),
        )

        entries = AccountLedgerEntry.objects.filter(
            assessment_id=assessment_id
        )

        self.assertEqual(entries.count(), 2)

        original_charge = entries.get(
            source_type='ASSESSMENT'
        )

        cancellation_entry = entries.get(
             source_type='CANCELLATION'
        )

        self.assertEqual(original_charge.entry_type,'DEBIT',)

        self.assertEqual(cancellation_entry.entry_type,'CREDIT',)

        self.assertEqual(original_charge.amount, cancellation_entry.amount,)
    # ==================================================
    # PAID ASSESSMENT CANNOT BE CANCELLED DIRECTLY
    # ==================================================

    def test_paid_assessment_cannot_be_cancelled_directly(self):

        payment_response = self.submit_payment(
            self.assessment, Decimal('1000.00'),)

        self.assertEqual(
            payment_response.status_code, status.HTTP_201_CREATED, payment_response.data,)

        cancel_response = self.client.post(
            reverse(
                'api-assessments-cancel', kwargs={'pk': self.assessment.pk},),

            {
                'reason': ('TEST DATA - attempt to cancel an already paid assessment')
            },
            format='json',
        )

        self.assertEqual(
            cancel_response.status_code, status.HTTP_400_BAD_REQUEST, cancel_response.data,)

        self.assessment.refresh_from_db()

        self.assertEqual(
            self.assessment.status,
            'VERIFIED',
        )

        self.assertEqual(
            AccountLedgerEntry.objects.filter(
                assessment=self.assessment,
                source_type='CANCELLATION',
            ).count(),
            0,
        )

    
def test_general_adjustment_posts_once_after_approval(self):

    adjustment = create_financial_adjustment(
        requested_by=self.president,
        property_obj=self.property,
        awardee=self.member,
        category=self.registration_category,
        assessment=self.assessment,
        kind='GENERAL',
        entry_type='CREDIT',
        amount=Decimal('100.00'),
        effective_date=timezone.localdate(),
        reason='TEST DATA - collection correction',
        authority_reference='TEST-ADJ-001',
    )

    self.assertEqual(adjustment.status, 'PENDING')

    approved = approve_financial_adjustment(
        adjustment.pk,
        self.president,
    )

    self.assertEqual(approved.status, 'APPROVED')

    entry = AccountLedgerEntry.objects.get(
        adjustment=adjustment
    )

    self.assertEqual(entry.entry_type, 'CREDIT')
    self.assertEqual(entry.amount, Decimal('100.00'))

    # Verify idempotency.
    from payments.ledger_services import post_financial_adjustment

    post_financial_adjustment(
        adjustment,
        self.president,
    )

    self.assertEqual(
        AccountLedgerEntry.objects.filter(
            adjustment=adjustment
        ).count(),
        1,
    )


def test_rejected_adjustment_does_not_post_to_ledger(self):

    adjustment = create_financial_adjustment(
        requested_by=self.president,
        property_obj=self.property,
        awardee=self.member,
        category=self.registration_category,
        assessment=self.assessment,
        kind='GENERAL',
        entry_type='CREDIT',
        amount=Decimal('100.00'),
        effective_date=timezone.localdate(),
        reason='TEST DATA - incorrect collection',
    )

    rejected = reject_financial_adjustment(
        adjustment.pk,
        self.president,
        'TEST DATA - supporting proof was not provided',
    )

    self.assertEqual(rejected.status, 'REJECTED')
    self.assertEqual(rejected.rejected_by, self.president)
    self.assertTrue(rejected.rejected_at)
    self.assertTrue(rejected.rejection_reason)

    self.assertFalse(
        AccountLedgerEntry.objects.filter(
            adjustment=adjustment
        ).exists()
    )


def test_government_refund_posts_only_after_completion(self):

    payment_response = self.submit_payment(
        self.assessment,
        Decimal('1000.00'),
    )

    self.assertEqual(
        payment_response.status_code,
        201,
        payment_response.data,
    )

    payment = Payment.objects.get(
        pk=payment_response.data['id']
    )

    adjustment = create_financial_adjustment(
        requested_by=self.president,
        payment=payment,
        kind='REFUND',
        entry_type='DEBIT',
        amount=Decimal('200.00'),
        effective_date=timezone.localdate(),
        reason='TEST DATA - City Government refund',
        authority_reference='CITY-REF-TEST-001',
    )

    approved = approve_financial_adjustment(
        adjustment.pk,
        self.president,
    )

    self.assertEqual(approved.status, 'APPROVED')

    # Approval must not post the refund yet.
    self.assertFalse(
        AccountLedgerEntry.objects.filter(
            adjustment=adjustment
        ).exists()
    )

    completed = complete_government_refund(
        adjustment.pk,
        self.president,
        'CITY-PAYOUT-TEST-001',
    )

    self.assertEqual(completed.status, 'COMPLETED')

    refund_entry = AccountLedgerEntry.objects.get(
        adjustment=adjustment
    )

    self.assertEqual(refund_entry.entry_type, 'DEBIT')
    self.assertEqual(refund_entry.source_type, 'REFUND')
    self.assertEqual(refund_entry.amount, Decimal('200.00'))

    self.assertEqual(
        refund_entry.reference,
        'CITY-PAYOUT-TEST-001',
    )


def test_refunds_cannot_exceed_original_payment(self):

    payment_response = self.submit_payment(
        self.assessment,
        Decimal('1000.00'),
    )

    payment = Payment.objects.get(
        pk=payment_response.data['id']
    )

    create_financial_adjustment(
        requested_by=self.president,
        payment=payment,
        kind='REFUND',
        entry_type='DEBIT',
        amount=Decimal('700.00'),
        effective_date=timezone.localdate(),
        reason='TEST DATA - first refund request',
        authority_reference='CITY-REF-TEST-002',
    )

    with self.assertRaises(ValidationError):

        create_financial_adjustment(
            requested_by=self.president,
            payment=payment,
            kind='REFUND',
            entry_type='DEBIT',
            amount=Decimal('400.00'),
            effective_date=timezone.localdate(),
            reason='TEST DATA - excessive refund request',
            authority_reference='CITY-REF-TEST-003',
        )



def test_assessment_verification_creates_ledger_charge(self):

    today = timezone.localdate()
    period_start = today.replace(day=1)

    from calendar import monthrange

    period_end = today.replace(
        day=monthrange(today.year, today.month)[1]
    )

    response = self.client.post(
        reverse('api-assessments-list'),
        {
            'property': self.property.pk,
            'category': self.monthly_category.pk,
            'description': 'TEST DATA - Live verification posting',
            'due_date': today.isoformat(),
            'period_start': period_start.isoformat(),
            'period_end': period_end.isoformat(),
        },
        format='json',
    )

    self.assertEqual(
        response.status_code,
        201,
        response.data,
    )

    assessment_id = response.data['id']

    verification = self.client.post(
        reverse(
            'api-assessments-verify',
            kwargs={'pk': assessment_id},
        ),
        {
            'verification_notes': 'TEST DATA - Approved',
        },
        format='json',
    )

    self.assertEqual(
        verification.status_code,
        200,
        verification.data,
    )

    entry = AccountLedgerEntry.objects.get(
        assessment_id=assessment_id,
        source_type='ASSESSMENT',
    )

    self.assertEqual(entry.entry_type, 'DEBIT')
    self.assertEqual(
        entry.amount,
        self.monthly_category.default_amount,
    )
    self.assertEqual(entry.awardee_id, self.member.pk)
