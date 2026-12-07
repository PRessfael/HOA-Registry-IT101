from decimal import Decimal

from django.db.models import Sum

from .models import PaymentAllocation


def get_assessment_total_paid(assessment):

    result = PaymentAllocation.objects.filter(
        assessment=assessment,
        payment__status='CONFIRMED'
    ).aggregate(
        total=Sum('amount')
    )

    return result['total'] or Decimal('0.00')


def get_assessment_balance(assessment):

    total_paid = get_assessment_total_paid(assessment)

    return assessment.amount - total_paid