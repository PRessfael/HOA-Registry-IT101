from decimal import Decimal

from django.db.models import Count, Sum, Q

from members.models import Member
from properties.models import Property
from assessments.models import Assessment
from payments.models import Payment, PaymentAllocation
from receipts.models import Receipt


ZERO = Decimal('0.00')


def get_collection_summary(start_date, end_date):

    # Confirmed payments within the selected date range
    confirmed_payments = Payment.objects.filter(
        status='CONFIRMED',
        payment_date__range=(start_date, end_date)
    )

    # Overall collection totals
    summary = confirmed_payments.aggregate(
        total_amount=Sum('amount'),
        transaction_count=Count('id')
    )

    total_amount = summary['total_amount'] or ZERO

    # Group collections by payment method
    method_summary = (
        confirmed_payments
        .values('payment_method')
        .annotate(
            total_amount=Sum('amount'),
            transaction_count=Count('id')
        )
        .order_by('payment_method')
    )

    method_labels = dict(Payment.METHOD_CHOICES)

    payment_methods = []

    for item in method_summary:

        payment_methods.append({
            'method': item['payment_method'],
            'method_label': method_labels.get(
                item['payment_method'],
                item['payment_method']
            ),
            'total_amount': item['total_amount'] or ZERO,
            'transaction_count': item['transaction_count'],
        })

    # Voided payments are reported separately
    voided_summary = Payment.objects.filter(
        status='VOID',
        payment_date__range=(start_date, end_date)
    ).aggregate(
        total_amount=Sum('amount'),
        transaction_count=Count('id')
    )

    return {
        'total_amount': total_amount,
        'transaction_count': summary['transaction_count'],
        'payment_methods': payment_methods,

        'voided_payments': {
            'total_amount': voided_summary['total_amount'] or ZERO,
            'transaction_count': voided_summary['transaction_count'],
        }
    }


def get_assessment_summary(start_date, end_date):

    # Only verified assessments with due dates in the period
    verified_assessments = Assessment.objects.filter(
        status='VERIFIED',
        due_date__range=(start_date, end_date)
    )

    # Total assessments
    summary = verified_assessments.aggregate(
        total_amount=Sum('amount'),
        assessment_count=Count('id')
    )

    total_assessed = summary['total_amount'] or ZERO

    # Payments allocated to those assessments
    allocated_summary = PaymentAllocation.objects.filter(
        assessment__in=verified_assessments,
        payment__status='CONFIRMED'
    ).aggregate(
        total_paid=Sum('amount')
    )

    total_paid = allocated_summary['total_paid'] or ZERO

    # Current outstanding balance
    balance = total_assessed - total_paid

    # Other assessment statuses
    pending_count = Assessment.objects.filter(
        status='PENDING',
        due_date__range=(start_date, end_date)
    ).count()

    rejected_count = Assessment.objects.filter(
        status='REJECTED',
        due_date__range=(start_date, end_date)
    ).count()

    return {
        'verified_assessment_count': summary['assessment_count'],
        'total_assessed': total_assessed,
        'currently_allocated_payments': total_paid,
        'current_outstanding_balance': balance,
        'pending_assessment_count': pending_count,
        'rejected_assessment_count': rejected_count,
    }


def get_membership_summary():

    summary = Member.objects.aggregate(
        total=Count('id'),

        active=Count(
            'id',
            filter=Q(status='ACTIVE')
        ),

        inactive=Count(
            'id',
            filter=Q(status='INACTIVE')
        )
    )

    return summary


def get_property_summary():

    summary = Property.objects.aggregate(
        total=Count('id'),

        occupied=Count(
            'id',
            filter=Q(occupancy_status='OCCUPIED')
        ),

        vacant=Count(
            'id',
            filter=Q(occupancy_status='VACANT')
        )
    )

    return summary


def get_receipt_summary(start_date, end_date):

    summary = Receipt.objects.filter(
        issue_date__range=(start_date, end_date)
    ).aggregate(

        total=Count('id'),

        issued=Count(
            'id',
            filter=Q(status='ISSUED')
        ),

        voided=Count(
            'id',
            filter=Q(status='VOID')
        )
    )

    return summary


def generate_report(start_date, end_date):

    return {

        'period': {
            'start_date': start_date,
            'end_date': end_date,
        },

        'collections': get_collection_summary(
            start_date,
            end_date
        ),

        'assessments': get_assessment_summary(
            start_date,
            end_date
        ),

        'receipts': get_receipt_summary(
            start_date,
            end_date
        ),

        'membership': get_membership_summary(),

        'properties': get_property_summary(),

        'report_notes': [
            'Collections include confirmed payments based on payment date.',
            'Voided payments are excluded from confirmed collections.',
            'Assessment totals are based on verified assessments whose due dates fall within the selected period.',
            'Assessment outstanding balances reflect current confirmed allocations, not historical period-end balances.',
            'Membership and property counts represent the current database state.'
        ]

    }