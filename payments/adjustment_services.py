from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import FinancialAdjustment
from .ledger_services import post_financial_adjustment

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    AccountLedgerEntry,
    FinancialAdjustment,
    Payment,
)

from .ledger_services import post_financial_adjustment


REFUND_RESERVED_STATUSES = [
    'PENDING',
    'APPROVED',
    'COMPLETED',
]


def _require_president(user):
    """Only an authenticated staff President may manage adjustments."""

    if not (
        user
        and user.is_authenticated
        and user.is_staff
        and getattr(user, 'role', None) == 'PRESIDENT'
    ):
        raise ValidationError(
            'Only the HOA President may perform this operation.'
        )


def _get_original_payment_entry(payment):
    """
    Find the original collection entry for a confirmed payment.

    The original ledger entry determines which awardee account
    receives the refund debit.
    """

    entries = list(
        AccountLedgerEntry.objects.filter(
            payment=payment,
            source_type='PAYMENT',
        ).select_related(
            'awardee',
            'property',
            'category',
            'assessment',
        ).order_by('pk')
    )

    if not entries:
        raise ValidationError(
            'The original payment collection was not found in the ledger.'
        )

    awardee_ids = {entry.awardee_id for entry in entries}
    property_ids = {entry.property_id for entry in entries}

    if len(awardee_ids) != 1 or len(property_ids) != 1:
        raise ValidationError(
            'The payment has inconsistent ledger ownership records.'
        )

    collected = sum(
        (entry.amount for entry in entries),
        Decimal('0.00'),
    )

    if collected != payment.amount:
        raise ValidationError(
            'The payment ledger total does not match the confirmed payment.'
        )

    return entries[0]


def _validate_refund_capacity(adjustment):
    """
    Ensure all pending, approved, and completed refunds
    for one payment do not exceed its confirmed collection.
    """

    payment = Payment.objects.select_for_update().get(
        pk=adjustment.payment_id
    )

    if payment.status != 'CONFIRMED':
        raise ValidationError(
            'Only confirmed payments can be refunded.'
        )

    original_entry = _get_original_payment_entry(payment)

    if adjustment.entry_type != 'DEBIT':
        raise ValidationError(
            'A government refund must be recorded as a debit.'
        )

    if not adjustment.authority_reference.strip():
        raise ValidationError(
            'A City Government authorization reference is required.'
        )

    if adjustment.property_id != original_entry.property_id:
        raise ValidationError(
            'The refund property does not match the original payment.'
        )

    if adjustment.awardee_id != original_entry.awardee_id:
        raise ValidationError(
            'The refund awardee does not match the original financial account.'
        )

    previous_refunds = FinancialAdjustment.objects.filter(
        payment=payment,
        kind='REFUND',
        status__in=REFUND_RESERVED_STATUSES,
    ).exclude(
        pk=adjustment.pk
    ).aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    available_amount = payment.amount - previous_refunds

    if adjustment.amount <= Decimal('0.00'):
        raise ValidationError(
            'The refund amount must be greater than zero.'
        )

    if adjustment.amount > available_amount:
        raise ValidationError(
            f'Refund exceeds the remaining refundable amount '
            f'of {available_amount}.'
        )


def _validate_adjustment_links(adjustment):
    """Validate property, awardee, assessment, and category relationships."""

    if adjustment.amount <= Decimal('0.00'):
        raise ValidationError(
            'The adjustment amount must be greater than zero.'
        )

    if adjustment.entry_type not in ['DEBIT', 'CREDIT']:
        raise ValidationError(
            'Invalid financial adjustment entry type.'
        )

    if adjustment.assessment_id:
        assessment = adjustment.assessment

        if assessment.property_id != adjustment.property_id:
            raise ValidationError(
                'The assessment does not belong to the selected property.'
            )

        if (
            adjustment.category_id
            and assessment.category_id != adjustment.category_id
        ):
            raise ValidationError(
                'The category does not match the selected assessment.'
            )

    if adjustment.kind == 'REFUND':
        if not adjustment.payment_id:
            raise ValidationError(
                'A government refund must identify its original payment.'
            )

        if adjustment.entry_type != 'DEBIT':
            raise ValidationError(
                'A government refund must be a debit.'
            )

        _validate_refund_capacity(adjustment)

    elif adjustment.payment_id:
        raise ValidationError(
            'Only refund adjustments may reference a payment.'
        )

    if adjustment.kind == 'OPENING_BALANCE':
        if adjustment.assessment_id:
            raise ValidationError(
                'An opening balance must not reference a new assessment.'
            )


@transaction.atomic
def create_financial_adjustment(
    *,
    requested_by,
    property_obj=None,
    awardee=None,
    category=None,
    assessment=None,
    payment=None,
    kind,
    entry_type,
    amount,
    effective_date,
    reason,
    authority_reference='',
):
    """Create a pending adjustment without posting a ledger entry."""

    _require_president(requested_by)

    if kind not in ['GENERAL', 'REFUND', 'OPENING_BALANCE']:
        raise ValidationError(
            'Invalid financial adjustment type.'
        )

    if kind == 'REFUND':
        if payment is None:
            raise ValidationError(
                'A government refund must reference its original payment.'
            )

        payment = Payment.objects.select_for_update().get(
            pk=payment.pk
        )

        if payment.status != 'CONFIRMED':
            raise ValidationError(
                'Only confirmed payments can be refunded.'
            )

        original_entry = _get_original_payment_entry(payment)

        # Derive the account and property from the original collection.
        # Do not let the requester redirect a refund to another member.
        property_obj = original_entry.property
        awardee = original_entry.awardee
        category = original_entry.category
        assessment = original_entry.assessment

        if entry_type != 'DEBIT':
            raise ValidationError(
                'A government refund must be a debit.'
            )

        if not authority_reference.strip():
            raise ValidationError(
                'A City Government authorization reference is required.'
            )

    else:
        if property_obj is None or awardee is None:
            raise ValidationError(
                'A property and awardee are required.'
            )

    if not reason or not reason.strip():
        raise ValidationError(
            'A reason is required for every financial adjustment.'
        )

    adjustment = FinancialAdjustment(
        property=property_obj,
        awardee=awardee,
        category=category,
        assessment=assessment,
        payment=payment,
        kind=kind,
        entry_type=entry_type,
        amount=amount,
        effective_date=effective_date,
        reason=reason.strip(),
        authority_reference=authority_reference.strip(),
        status='PENDING',
        requested_by=requested_by,
    )

    adjustment.full_clean()
    adjustment.save()

    _validate_adjustment_links(adjustment)

    return adjustment


@transaction.atomic
def approve_financial_adjustment(adjustment_id, approved_by):
    """Approve an adjustment and post it when its type allows posting."""

    _require_president(approved_by)

    adjustment = FinancialAdjustment.objects.select_for_update().get(
        pk=adjustment_id
    )

    if adjustment.status != 'PENDING':
        raise ValidationError(
            'Only pending adjustments can be approved.'
        )

    _validate_adjustment_links(adjustment)

    adjustment.status = 'APPROVED'
    adjustment.approved_by = approved_by
    adjustment.approved_at = timezone.now()

    adjustment.save(
        update_fields=[
            'status',
            'approved_by',
            'approved_at',
        ]
    )

    # Refund approval is not refund completion.
    # Do not post its debit until the external refund is completed.
    if adjustment.kind != 'REFUND':
        post_financial_adjustment(
            adjustment,
            approved_by,
        )

    return adjustment


@transaction.atomic
def reject_financial_adjustment(
    adjustment_id,
    rejected_by,
    rejection_reason,
):
    """Reject a pending adjustment and preserve the rejection history."""

    _require_president(rejected_by)

    if not rejection_reason or not rejection_reason.strip():
        raise ValidationError(
            'A rejection reason is required.'
        )

    adjustment = FinancialAdjustment.objects.select_for_update().get(
        pk=adjustment_id
    )

    if adjustment.status != 'PENDING':
        raise ValidationError(
            'Only pending adjustments can be rejected.'
        )

    adjustment.status = 'REJECTED'
    adjustment.rejected_by = rejected_by
    adjustment.rejected_at = timezone.now()
    adjustment.rejection_reason = rejection_reason.strip()

    adjustment.save(
        update_fields=[
            'status',
            'rejected_by',
            'rejected_at',
            'rejection_reason',
        ]
    )

    return adjustment


@transaction.atomic
def complete_government_refund(
    adjustment_id,
    completed_by,
    completion_reference,
):
    """
    Record an externally completed government refund and post its debit.
    This function does not initiate or send money.
    """

    _require_president(completed_by)

    if not completion_reference or not completion_reference.strip():
        raise ValidationError(
            'The actual refund completion reference is required.'
        )

    adjustment = FinancialAdjustment.objects.select_for_update().get(
        pk=adjustment_id
    )

    if adjustment.kind != 'REFUND':
        raise ValidationError(
            'Only refund adjustments can be completed as government refunds.'
        )

    if adjustment.status != 'APPROVED':
        raise ValidationError(
            'The refund must be approved before completion.'
        )

    if not adjustment.authority_reference.strip():
        raise ValidationError(
            'The City Government authorization reference is missing.'
        )

    _validate_adjustment_links(adjustment)

    adjustment.status = 'COMPLETED'
    adjustment.completed_by = completed_by
    adjustment.completed_at = timezone.now()
    adjustment.completion_reference = completion_reference.strip()
    adjustment.effective_date = timezone.localdate()

    adjustment.save(
        update_fields=[
            'status',
            'completed_by',
            'completed_at',
            'completion_reference',
            'effective_date',
        ]
    )

    post_financial_adjustment(
        adjustment,
        completed_by,
    )

    return adjustment
