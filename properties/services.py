from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    Property,
    MembershipAssignment,
    Occupant,
    AwardeeSuccession,
)


def check_president(user):

    if not (
        user
        and user.is_authenticated
        and user.is_staff
        and user.role == 'PRESIDENT'
    ):
        raise ValidationError(
            'Only the President can approve awardee succession.'
        )


@transaction.atomic
def record_awardee_succession(
    previous_assignment_id,
    successor_member,
    effective_date,
    recorded_by,
    document_reference='',
    notes=''
):

    # 1. Only the President can initiate and approve succession.
    check_president(recorded_by)

    # 2. Lock the previous assignment and property.
    previous = MembershipAssignment.objects.select_for_update().get(
        pk=previous_assignment_id
    )

    property_obj = Property.objects.select_for_update().get(
        pk=previous.property_id
    )

    # 3. Confirm that the previous assignment is active.
    if previous.end_date is not None:
        raise ValidationError(
            'The previous awardee assignment has already ended.'
        )

    if previous.relationship not in ['AWARDEE', 'OWNER']:
        raise ValidationError(
            'The selected assignment is not a recognized awardee assignment.'
        )

    # 4. Define succession dates.
    if effective_date <= previous.start_date:
        raise ValidationError(
            'The succession date must be after the previous assignment start date.'
        )

    previous_end_date = effective_date - timedelta(days=1)

    # 5. Confirm exactly one current awardee assignment.
    current_awardees = MembershipAssignment.objects.filter(
        property=property_obj,
        relationship__in=['AWARDEE', 'OWNER'],
        end_date__isnull=True
    )

    if (
        current_awardees.count() != 1
        or current_awardees.first().pk != previous.pk
    ):
        raise ValidationError(
            'Resolve existing awardee assignments before succession.'
        )

    # 6. Prevent the heir from being an existing awardee of another lot.
    existing_awardee = MembershipAssignment.objects.filter(
        member=successor_member,
        relationship__in=['AWARDEE', 'OWNER'],
        end_date__isnull=True
    ).exclude(
        pk=previous.pk
    ).exists()

    if existing_awardee:
        raise ValidationError(
            'The successor is already an awardee of another property.'
        )

    if successor_member.status != 'ACTIVE':
        raise ValidationError(
            'The successor must be an active member.'
        )

    if successor_member.pk == previous.member_id:
        raise ValidationError(
            'The successor must be different from the previous awardee.'
        )

    # 7. Check whether the successor already has an
    # active household/tenant assignment on this same property.
    successor_assignments = list(
        MembershipAssignment.objects.select_for_update().filter(
            member=successor_member,
            property=property_obj,
            end_date__isnull=True
        ).exclude(pk=previous.pk)
    )

    for assignment in successor_assignments:

        if assignment.relationship in ['AWARDEE', 'OWNER']:
            raise ValidationError(
                'The successor already has an active awardee assignment.'
            )

        if assignment.start_date > previous_end_date:
            raise ValidationError(
                'The successor has an assignment that starts after the proposed succession cutoff.'
            )

        assignment.end_date = previous_end_date

        assignment.save(
            update_fields=['end_date']
        )

    # 8. Retrieve the previous household's active occupants.
    previous_occupants = list(
        Occupant.objects.select_for_update().filter(
            assignment=previous,
            end_date__isnull=True
        )
    )

    for occupant in previous_occupants:

        if occupant.start_date > previous_end_date:
            raise ValidationError(
                'An occupant starts after the proposed succession cutoff.'
            )

        occupant.end_date = previous_end_date

        occupant.save(
            update_fields=['end_date']
        )

    # 9. End the old awardee assignment.
    previous.end_date = previous_end_date

    previous.save(
        update_fields=['end_date']
    )

    # 10. Create the successor's new awardee assignment.
    successor_assignment = MembershipAssignment.objects.create(
        member=successor_member,
        property=property_obj,
        relationship='AWARDEE',
        is_primary_contact=True,
        start_date=effective_date,
        notes='Recorded through awardee succession.'
    )

    # 11. Preserve the previous household information.
    for occupant in previous_occupants:

        Occupant.objects.create(
            assignment=successor_assignment,
            first_name=occupant.first_name,
            middle_name=occupant.middle_name,
            last_name=occupant.last_name,
            suffix=occupant.suffix,
            contact_number=occupant.contact_number,
            relationship_to_awardee=occupant.relationship_to_awardee,
            classification=occupant.classification,
            is_actual_occupant=occupant.is_actual_occupant,
            is_family_member=occupant.is_family_member,
            can_pay_dues=occupant.can_pay_dues,
            start_date=effective_date,
            remarks=occupant.remarks
        )

    # 12. Create the succession history.
    succession = AwardeeSuccession(
        property=property_obj,
        previous_assignment=previous,
        successor_assignment=successor_assignment,
        effective_date=effective_date,
        basis='INHERITANCE',
        document_reference=document_reference,
        notes=notes,
        recorded_by=recorded_by,
        approved_by=recorded_by
    )

    succession.full_clean()
    succession.save()

    return succession