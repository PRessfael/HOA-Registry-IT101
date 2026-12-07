from django.db import transaction
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from datetime import date
from decimal import Decimal

from rest_framework import serializers

from .models import Payment, PaymentAllocation
from .services import get_assessment_balance

from assessments.models import Assessment
from members.models import Member
from properties.models import MembershipAssignment

from receipts.models import Receipt
from receipts.services import issue_receipt
from properties.models import Occupant

from .policies import validate_cash_payment
from .transaction_services import record_cash_payment


def test_monthly_dues_rejected_until_registration_is_paid(self):

    # First try paying monthly dues without paying registration.
    with self.assertRaises(ValidationError):

        validate_cash_payment(
            payer=self.awardee,
            assessment=self.monthly_assessment,
            amount=Decimal('500.00'),
            paid_by_occupant=self.authorized_occupant
        )

    # Settle registration fee.
    registration_payment = record_cash_payment(
        payer=self.awardee,
        assessment=self.registration_assessment,
        amount=Decimal('1000.00'),
        payment_date=date.today(),
        received_by=self.president
    )

    # Now monthly dues should be payable.
    monthly_payment = record_cash_payment(
        payer=self.awardee,
        assessment=self.monthly_assessment,
        amount=Decimal('500.00'),
        payment_date=date.today(),
        received_by=self.president,
        paid_by_occupant=self.authorized_occupant
    )

    self.assertEqual(
        registration_payment.status,
        'CONFIRMED'
    )

    self.assertEqual(
        monthly_payment.status,
        'CONFIRMED'
    )