from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.db.models import Q
from properties.models import MembershipAssignment

from properties.models import MembershipAssignment

from .models import AccountLedgerEntry, PaymentAllocation


def create_ledger_entry(
    *,
    awardee,
    property_obj,
    entry_type,
    source_type,
    amount,
    effective_date,
    source_key,
    recorded_by,
    description,
    category=None,
    assessment=None,
    payment=None,
    adjustment=None,
    reference=''
):

    entry, created = AccountLedgerEntry.objects.get_or_create(
        source_key=source_key,
        defaults={
            'awardee': awardee,
            'property': property_obj,
            'category': category,
            'assessment': assessment,
            'payment': payment,
            'adjustment': adjustment,
            'entry_type': entry_type,
            'source_type': source_type,
            'amount': amount,
            'effective_date': effective_date,
            'recorded_by': recorded_by,
            'description': description,
            'reference': reference,
        }
    )

    return entry


def get_current_awardee(property_obj):

    assignments = MembershipAssignment.objects.filter(
        property=property_obj,
        relationship__in=['AWARDEE', 'OWNER'],
        end_date__isnull=True
    )

    if assignments.count() != 1:
        raise ValidationError('A property must have exactly one current recognized awardee.')

    return assignments.first().member


@transaction.atomic
def post_assessment_charge(assessment, recorded_by):

    # 1. Determine the effective date FIRST.
    if assessment.verified_at:
        effective_date = timezone.localtime(assessment.verified_at).date()
    else:
        effective_date = timezone.localdate()

    # 2. Find the awardee active on that date.
    awardee = get_awardee_for_date(assessment.property, effective_date,)

    # Keep the remaining existing ledger-posting logic below.

    if assessment.status != 'VERIFIED':
        raise ValidationError('Only verified assessments can be posted to the ledger.')

    if assessment.property.title_status != 'TITLED':
        raise ValidationError('Untitled properties cannot receive assessment charges.')
    

    return create_ledger_entry(
        awardee=awardee,
        property_obj=assessment.property,
        category=assessment.category,
        assessment=assessment,
        entry_type='DEBIT',
        source_type='ASSESSMENT',
        amount=assessment.amount,
        effective_date=effective_date,
        source_key=f'ASSESSMENT:{assessment.pk}:CHARGE',
        recorded_by=recorded_by,
        description=assessment.description,
        reference=f'ASSESSMENT-{assessment.pk}'
    )


@transaction.atomic
def post_payment_collection(payment, recorded_by):

    if payment.status != 'CONFIRMED':
        raise ValidationError('Only confirmed payments can be posted to the ledger.')

    allocations = PaymentAllocation.objects.filter(payment = payment).select_related('assessment', 'assessment__category')

    if not allocations.exists():
        raise ValidationError('A payment must have an assessment allocation.')

    entries = []

    for allocation in allocations:

        entries.append(
            create_ledger_entry(
                awardee=payment.payer,
                property_obj=payment.property,
                category=allocation.assessment.category,
                assessment=allocation.assessment,
                payment=payment,
                entry_type='CREDIT',
                source_type='PAYMENT',
                amount=allocation.amount,
                effective_date=payment.payment_date,
                source_key=(
                    f'PAYMENT:{payment.pk}:'
                    f'ALLOCATION:{allocation.pk}'
                ),
                recorded_by=recorded_by,
                description='Cash collection',
                reference=payment.reference_number or ''
            )
        )

    return entries


@transaction.atomic
def post_assessment_cancellation(assessment, recorded_by, reason):

    # An assessment that has already been paid cannot simply be cancelled.
    confirmed_allocations = PaymentAllocation.objects.filter(
        assessment=assessment,
        payment__status='CONFIRMED'
    )

    if confirmed_allocations.exists():
        raise ValidationError(
            'A paid assessment requires an approved financial adjustment.'
        )

    original_entry = AccountLedgerEntry.objects.filter(
        source_key=f'ASSESSMENT:{assessment.pk}:CHARGE'
    ).first()

    if not original_entry:
        raise ValidationError(
            'The original assessment charge was not found in the ledger.'
        )

    return create_ledger_entry(
        awardee=original_entry.awardee,
        property_obj=assessment.property,
        category=assessment.category,
        assessment=assessment,
        entry_type='CREDIT',
        source_type='CANCELLATION',
        amount=original_entry.amount,
        effective_date=timezone.localdate(),
        source_key=f'ASSESSMENT:{assessment.pk}:CANCELLATION',
        recorded_by=recorded_by,
        description=reason,
        reference=f'ASSESSMENT-CANCEL-{assessment.pk}'
    )




@transaction.atomic
def post_financial_adjustment(adjustment, recorded_by):
    """Post one approved adjustment or completed government refund.

    Returns the existing ledger entry if this adjustment
    has already been posted.
    """

    # Always retrieve the latest adjustment from the database.
    # This also locks the record while the posting operation runs.
    adjustment = (
        adjustment.__class__.objects
        .select_for_update()
        .get(pk=adjustment.pk)
    )

    # Check whether this adjustment has already been posted.
    # This must happen BEFORE checking its status.
    existing_entry = AccountLedgerEntry.objects.filter(
        adjustment_id=adjustment.pk
    ).first()

    if existing_entry:
        return existing_entry

    # Only approved adjustments or completed refunds may be posted.
    if adjustment.status not in ['APPROVED', 'COMPLETED']:
        raise ValidationError('The adjustment has not been approved.')

    if adjustment.kind == 'REFUND':
        if adjustment.status != 'COMPLETED':
            raise ValidationError(
                'A refund can only be posted after actual completion.'
            )

        if not adjustment.payment_id:
            raise ValidationError(
                'The original payment must be identified.'
            )

        if not (adjustment.authority_reference or '').strip():
            raise ValidationError(
                'A City Government authorization reference is required.'
            )

        if not (adjustment.completion_reference or '').strip():
            raise ValidationError(
                'The actual refund completion reference is required.'
            )

        if adjustment.entry_type != 'DEBIT':
            raise ValidationError(
                'A refund must be posted as a debit.'
            )

        source_type = 'REFUND'
        reference = adjustment.completion_reference

    elif adjustment.kind == 'OPENING_BALANCE':
        source_type = 'OPENING_BALANCE'
        reference = (
            adjustment.authority_reference
            or f'OPENING-BALANCE-{adjustment.pk}'
        )

    else:
        source_type = 'ADJUSTMENT'
        reference = (
            adjustment.authority_reference
            or f'ADJUSTMENT-{adjustment.pk}'
        )

    return create_ledger_entry(
        awardee=adjustment.awardee,
        property_obj=adjustment.property,
        category=adjustment.category,
        assessment=adjustment.assessment,
        payment=adjustment.payment,
        adjustment=adjustment,
        entry_type=adjustment.entry_type,
        source_type=source_type,
        amount=adjustment.amount,
        effective_date=adjustment.effective_date,
        source_key=f'ADJUSTMENT:{adjustment.pk}',
        recorded_by=recorded_by,
        description=adjustment.reason,
        reference=reference,
    )



def get_awardee_for_date(property_obj, effective_date):

    assignments = MembershipAssignment.objects.filter(
        property=property_obj,
        relationship__in=['AWARDEE', 'OWNER'],
        start_date__lte=effective_date
    ).filter(
        Q(end_date__isnull=True)
        | Q(end_date__gte=effective_date)
    )

    if assignments.count() != 1:
        raise ValidationError(
            'Could not identify exactly one awardee on the assessment date.'
        )

    return assignments.first().member