from decimal import Decimal

from django.core.exceptions import ValidationError

from assessments.models import Assessment
from properties.models import MembershipAssignment

from .services import get_assessment_balance


ALLOWED_CATEGORIES = {
    'registration-fee',
    'monthly-dues',
}


def normalize_category_code(code):

    return (
        code.strip()
        .lower()
        .replace('_', '-')
    )


def get_current_awardee_assignment(payer, property_obj):

    assignments = MembershipAssignment.objects.filter(
        member=payer,
        property=property_obj,
        relationship__in=['AWARDEE', 'OWNER'],
        end_date__isnull=True
    )

    if assignments.count() != 1:
        raise ValidationError(
            'The property must have exactly one current awardee assignment.'
        )

    return assignments.first()


def validate_cash_payment(
    payer,
    assessment,
    amount,
    paid_by_occupant=None
):

    # 1. Validate the awardee.
    if payer.status != 'ACTIVE':
        raise ValidationError(
            'The awardee must have an active member record.'
        )

    # 2. Validate the assessment.
    if assessment.status != 'VERIFIED':
        raise ValidationError(
            'Only verified assessments can receive payments.'
        )

    # 3. Validate property title.
    if assessment.property.title_status != 'TITLED':
        raise ValidationError(
            'Only titled properties are eligible for payment.'
        )

    # 4. Verify that the payer is the current awardee.
    assignment = get_current_awardee_assignment(
        payer,
        assessment.property
    )

    # 5. Validate the actual person paying.
    if paid_by_occupant:

        if paid_by_occupant.assignment_id != assignment.pk:
            raise ValidationError(
                'The actual payer must belong to the awardee household.'
            )

        if not paid_by_occupant.is_current:
            raise ValidationError(
                'The selected family member is no longer active.'
            )

        if not paid_by_occupant.is_family_member:
            raise ValidationError(
                'Only the awardee or an eligible family member may pay.'
            )

        if not paid_by_occupant.can_pay_dues:
            raise ValidationError(
                'This family member is not authorized to pay dues.'
            )

    # 6. Validate assessment category.
    code = normalize_category_code(assessment.category.code)

    if code not in ALLOWED_CATEGORIES:
        raise ValidationError(
            'Only Registration Fee and Monthly Dues can be paid.'
        )

    # 7. Determine the outstanding balance.
    balance = get_assessment_balance(assessment)

    if balance <= Decimal('0.00'):
        raise ValidationError(
            'This assessment has already been fully paid.'
        )

    # 8. Require complete payment.
    if amount != balance:
        raise ValidationError(
            f'Full payment is required. '
            f'Outstanding amount: PHP {balance:,.2f}.'
        )

    # 9. Registration Fee must be settled first.
    if code == 'monthly-dues':

        registration_assessments = Assessment.objects.filter(
            property=assessment.property,
            status='VERIFIED'
        ).select_related('category')

        registrations = [
            item
            for item in registration_assessments
            if normalize_category_code(item.category.code)
            == 'registration-fee'
        ]

        if not registrations:
            raise ValidationError(
                'A verified Registration Fee assessment must exist first.'
            )

        for registration in registrations:

            registration_balance = get_assessment_balance(
                registration
            )

            if registration_balance > Decimal('0.00'):
                raise ValidationError(
                    'The Registration Fee must be fully paid before '
                    'Monthly Dues can be paid.'
                )

    return assignment