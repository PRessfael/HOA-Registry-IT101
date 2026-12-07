from django.db.models import Prefetch

from members.models import Member
from properties.models import MembershipAssignment
from payments.models import Payment
from receipts.models import Receipt


def get_member_name(member):
    parts = [
        member.first_name,
        member.middle_name,
        member.last_name,
        member.suffix,
    ]

    return ' '.join(
        part.strip()
        for part in parts
        if part and part.strip()
    )


def get_member_lot_payment_report(start_date=None, end_date=None):

    # Get current active property assignments.
    active_assignments = (
        MembershipAssignment.objects
        .filter(end_date__isnull=True)
        .select_related('property')
        .order_by(
            'property__block_number',
            'property__lot_number'
        )
    )

    # Retrieve members and prefetch their active assignments.
    members = (
        Member.objects
        .order_by('last_name', 'first_name')
        .prefetch_related(
            Prefetch(
                'property_assignments',
                queryset=active_assignments,
                to_attr='report_active_assignments'
            )
        )
    )

    # --------------------------------------
    # MEMBER AND LOT REGISTER
    # --------------------------------------

    member_rows = []

    for member in members:

        assignments = member.report_active_assignments

        if not assignments:

            member_rows.append({
                'member_id': member.pk,
                'member_name': get_member_name(member),
                'contact_number': member.contact_number,
                'email': member.email,
                'member_status': member.status,
                'block_number': '',
                'lot_number': '',
                'relationship': '',
                'primary_contact': '',
            })

            continue

        for assignment in assignments:

            property_obj = assignment.property

            member_rows.append({
                'member_id': member.pk,
                'member_name': get_member_name(member),
                'contact_number': member.contact_number,
                'email': member.email,
                'member_status': member.status,
                'block_number': property_obj.block_number,
                'lot_number': property_obj.lot_number,
                'relationship': assignment.relationship,
                'primary_contact': (
                    'Yes' if assignment.is_primary_contact else 'No'
                ),
            })

    # --------------------------------------
    # PAYMENT HISTORY
    # --------------------------------------

    payments = (
        Payment.objects
        .select_related(
            'payer',
            'property',
            'received_by'
        )
        .order_by('-payment_date', '-pk')
    )

    if start_date:
        payments = payments.filter(
            payment_date__gte=start_date
        )

    if end_date:
        payments = payments.filter(
            payment_date__lte=end_date
        )

    payment_ids = payments.values_list('pk', flat=True)

    receipt_numbers = dict(
        Receipt.objects
        .filter(payment_id__in=payment_ids)
        .values_list('payment_id', 'receipt_number')
    )

    payment_rows = []

    confirmed_total = 0
    voided_total = 0

    for payment in payments:

        payer_name = get_member_name(payment.payer)

        property_obj = payment.property

        received_by_name = ''

        if payment.received_by:
            received_by_name = (
                payment.received_by.get_full_name()
                or payment.received_by.username
            )

        payment_rows.append({
            'payment_id': payment.pk,
            'payment_date': payment.payment_date,
            'receipt_number': receipt_numbers.get(payment.pk, ''),
            'payer_name': payer_name,
            'block_number': property_obj.block_number,
            'lot_number': property_obj.lot_number,
            'payment_method': payment.payment_method,
            'reference_number': payment.reference_number,
            'amount': payment.amount,
            'payment_status': payment.status,
            'received_by': received_by_name,
        })

        if payment.status == 'CONFIRMED':
            confirmed_total += payment.amount

        elif payment.status == 'VOID':
            voided_total += payment.amount

    summary = {
        'total_members': Member.objects.count(),
        'active_assignments': MembershipAssignment.objects.filter(
            end_date__isnull=True
        ).count(),
        'total_payments': len(payment_rows),
        'confirmed_total': confirmed_total,
        'voided_total': voided_total,
    }

    return {
        'member_rows': member_rows,
        'payment_rows': payment_rows,
        'summary': summary,
        'start_date': start_date,
        'end_date': end_date,
    }