
import json

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from accounts.permissions import IsPresident, IsStaffUser

from assessments.models import Assessment
from payments.models import (
    AccountLedgerEntry,
    FinancialAdjustment,
    Payment,
    PaymentAllocation,
)

from .models import FinancialReportVerification
from .financial_ledger_services import get_financial_ledger_report


def _missing_ledger_postings(end_date):
    """
    Read-only check of financial events that should already
    have corresponding ledger entries by the report end date.
    """

    issues = []

    # ==========================================
    # ASSESSMENTS
    # ==========================================

    assessments = Assessment.objects.select_related(
        'property'
    ).all()

    for assessment in assessments:

        if assessment.status == 'VERIFIED':

            effective_date = (
                timezone.localtime(
                    assessment.verified_at
                ).date()
                if assessment.verified_at
                else timezone.localdate()
            )

            if effective_date > end_date:
                continue

            charge_key = (
                f'ASSESSMENT:{assessment.pk}:CHARGE'
            )

            if not AccountLedgerEntry.objects.filter(
                source_key=charge_key
            ).exists():

                issues.append(
                    f'Assessment {assessment.pk} is missing '
                    'its assessment debit.'
                )

        elif assessment.status in ['CANCELLED', 'VOID']:

            original = AccountLedgerEntry.objects.filter(
                source_key=(
                    f'ASSESSMENT:{assessment.pk}:CHARGE'
                )
            ).first()

            if original and original.effective_date <= end_date:

                cancellation_key = (
                    f'ASSESSMENT:{assessment.pk}:CANCELLATION'
                )

                if not AccountLedgerEntry.objects.filter(
                    source_key=cancellation_key
                ).exists():

                    issues.append(
                        f'Cancelled assessment {assessment.pk} '
                        'is missing its reversal.'
                    )

    # ==========================================
    # PAYMENTS
    # ==========================================

    payments = Payment.objects.filter(
        status='CONFIRMED',
        payment_date__lte=end_date,
    )

    for payment in payments:

        allocations = list(
            PaymentAllocation.objects.filter(
                payment=payment
            )
        )

        if not allocations:

            issues.append(
                f'Payment {payment.pk} has no allocation.'
            )

            continue

        for allocation in allocations:

            source_key = (
                f'PAYMENT:{payment.pk}:'
                f'ALLOCATION:{allocation.pk}'
            )

            if not AccountLedgerEntry.objects.filter(
                source_key=source_key
            ).exists():

                issues.append(
                    f'Payment {payment.pk}, allocation '
                    f'{allocation.pk}, is missing its collection credit.'
                )

    # ==========================================
    # FINANCIAL ADJUSTMENTS
    # ==========================================

    adjustments = FinancialAdjustment.objects.all()

    for adjustment in adjustments:

        if adjustment.effective_date > end_date:
            continue

        should_be_posted = (
            adjustment.status == 'APPROVED'
            and adjustment.kind != 'REFUND'
        ) or (
            adjustment.status == 'COMPLETED'
        )

        if not should_be_posted:
            continue

        source_key = f'ADJUSTMENT:{adjustment.pk}'

        if not AccountLedgerEntry.objects.filter(
            source_key=source_key
        ).exists():

            issues.append(
                f'Adjustment {adjustment.pk} is missing its ledger entry.'
            )

    return issues


def _serialize_verification(record, include_snapshot=False):

    data = {
        'id': record.pk,
        'report_type': record.report_type,
        'period_start': record.period_start.isoformat(),
        'period_end': record.period_end.isoformat(),
        'version': record.version,
        'verified_by': record.verified_by.username,
        'verified_at': record.verified_at.isoformat(),
        'verification_notes': record.verification_notes,
    }

    if include_snapshot:
        data['snapshot'] = record.snapshot

    return data


# ==========================================
# CREATE / VERIFY FINANCIAL LEDGER REPORT
# ==========================================

@api_view(['POST'])
@permission_classes([IsPresident])
def verify_financial_ledger_report(request):

    start_date = parse_date(
        request.data.get('start_date', '')
    )

    end_date = parse_date(
        request.data.get('end_date', '')
    )

    if not start_date or not end_date:

        return Response(
            {'detail': 'Valid start and end dates are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if start_date > end_date:

        return Response(
            {'detail': 'Start date cannot be later than end date.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # A financial report must not be certified if its
    # underlying transaction history is incomplete.
    missing = _missing_ledger_postings(end_date)

    if missing:

        return Response(
            {
                'detail': (
                    'The financial ledger cannot be verified '
                    'because some transactions are not posted.'
                ),
                'missing_postings': missing[:50],
                'total_issues': len(missing),
            },
            status=status.HTTP_409_CONFLICT,
        )

    report = get_financial_ledger_report(
        start_date,
        end_date,
    )

    snapshot = json.loads(
        json.dumps(report, default=str)
    )

    try:

        with transaction.atomic():

            previous_version = (
                FinancialReportVerification.objects
                .filter(
                    report_type='FINANCIAL_LEDGER',
                    period_start=start_date,
                    period_end=end_date,
                )
                .aggregate(
                    latest=Max('version')
                )['latest'] or 0
            )

            verification = FinancialReportVerification.objects.create(
                report_type='FINANCIAL_LEDGER',
                period_start=start_date,
                period_end=end_date,
                version=previous_version + 1,
                snapshot=snapshot,
                verified_by=request.user,
                verification_notes=request.data.get(
                    'verification_notes',
                    '',
                ),
            )

    except IntegrityError:

        return Response(
            {
                'detail': (
                    'A report version was created concurrently. '
                    'Refresh the verification history and retry.'
                )
            },
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        {
            'message': 'Financial ledger report verified successfully.',
            **_serialize_verification(verification),
        },
        status=status.HTTP_201_CREATED,
    )


# ==========================================
# LIST VERIFICATION HISTORY
# ==========================================

@api_view(['GET'])
@permission_classes([IsStaffUser])
def financial_ledger_verification_list(request):

    records = FinancialReportVerification.objects.filter(
        report_type='FINANCIAL_LEDGER'
    ).select_related(
        'verified_by'
    ).order_by(
        '-period_end',
        '-version',
    )

    return Response(
        {
            'count': records.count(),
            'results': [
                _serialize_verification(record)
                for record in records[:100]
            ],
        },
        status=status.HTTP_200_OK,
    )


# ==========================================
# RETRIEVE ONE VERIFICATION SNAPSHOT
# ==========================================

@api_view(['GET'])
@permission_classes([IsStaffUser])
def financial_ledger_verification_detail(request, pk):

    record = get_object_or_404(
        FinancialReportVerification.objects.select_related(
            'verified_by'
        ),
        pk=pk,
        report_type='FINANCIAL_LEDGER',
    )

    return Response(
        _serialize_verification(
            record,
            include_snapshot=True,
        ),
        status=status.HTTP_200_OK,
    )
