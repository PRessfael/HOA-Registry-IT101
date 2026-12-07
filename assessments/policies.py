from django.core.exceptions import ValidationError

from .models import Assessment


ALLOWED_ASSESSMENT_CATEGORIES = {
    'registration-fee': 'ONE_TIME',
    'monthly-dues': 'MONTHLY',
}


def normalize_category_code(code):

    return (
        code.strip()
        .lower()
        .replace('_', '-')
    )


def validate_assessment_rules(
    property_obj,
    category,
    period_start=None,
    period_end=None,
    instance=None
):

    # 1. Only titled properties are eligible.
    if property_obj.title_status != 'TITLED':
        raise ValidationError(
            'Assessments can only be created for titled properties.'
        )

    # 2. Category must be active.
    if not category.is_active:
        raise ValidationError(
            'This assessment category is inactive.'
        )

    # 3. Only the two approved categories are currently allowed.
    code = normalize_category_code(category.code)

    if code not in ALLOWED_ASSESSMENT_CATEGORIES:
        raise ValidationError(
            'Only Registration Fee and Monthly Dues are currently allowed.'
        )

    # 4. Verify that the category frequency matches its purpose.
    expected_frequency = ALLOWED_ASSESSMENT_CATEGORIES[code]

    if category.frequency != expected_frequency:
        raise ValidationError(
            'The assessment category has an incorrect frequency setting.'
        )

    # 5. Monthly assessments need a valid period.
    if code == 'monthly-dues':

        if not period_start or not period_end:
            raise ValidationError(
                'Monthly dues require a start date and end date.'
            )

        if (
            period_start.year != period_end.year
            or period_start.month != period_end.month
        ):
            raise ValidationError(
                'A monthly assessment must cover one calendar month.'
            )

    # 6. Prevent duplicate registration fees for the same property.
    if code == 'registration-fee':

        existing = Assessment.objects.filter(
            property=property_obj,
            category__code__in=[
                'registration-fee',
                'registration_fee',
            ]
        ).exclude(
            status='CANCELLED'
        )

        if instance:
            existing = existing.exclude(pk=instance.pk)

        if existing.exists():
            raise ValidationError(
                'A registration fee assessment already exists for this property.'
            )

    # 7. Prevent duplicate monthly assessments for the same property
    # and calendar month.
    if code == 'monthly-dues':

        existing = Assessment.objects.filter(
            property=property_obj,
            category=category,
            period_start__year=period_start.year,
            period_start__month=period_start.month
        ).exclude(
            status='CANCELLED'
        )

        if instance:
            existing = existing.exclude(pk=instance.pk)

        if existing.exists():
            raise ValidationError(
                'Monthly dues have already been assessed for this property and period.'
            )