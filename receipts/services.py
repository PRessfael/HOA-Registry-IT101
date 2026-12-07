from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Receipt


def issue_receipt(payment):

    # Only confirmed payments can receive receipts
    if payment.status != 'CONFIRMED':

        raise ValidationError(
            'A receipt can only be issued for a confirmed payment.'
        )

    # Prepare payer name
    payer = payment.payer

    payer_name = " ".join(
        part for part in [
            payer.first_name,
            payer.middle_name,
            payer.last_name,
            payer.suffix,
        ]
        if part
    )

    # Prepare property information
    property_description = (
        f"Block {payment.property.block_number} "
        f"- Lot {payment.property.lot_number}"
    )

    # Generate receipt number
    issue_date = timezone.localdate()

    receipt_number = (
        f"HOA-{issue_date.year}-{payment.pk:06d}"
    )

    # Save or retrieve existing receipt
    receipt, created = Receipt.objects.get_or_create(

        payment=payment,

        defaults={

            'receipt_number': receipt_number,

            'issue_date': issue_date,

            'payer_name': payer_name,

            'property_description': property_description,

            'amount': payment.amount,

            'payment_date': payment.payment_date,

            'payment_method': payment.get_payment_method_display(),

            'reference_number': payment.reference_number,

            'received_by_name': (
                payment.received_by.get_full_name()
                or payment.received_by.username
            ),
            
            'issued_by_name': (
                payment.received_by.get_full_name()
                or payment.received_by.username
            ),

            'issued_by': payment.received_by,

            'status': 'ISSUED',
        }
    )

    return receipt