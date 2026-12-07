from django.db import transaction
from django.core.exceptions import ValidationError

from assessments.models import Assessment

from .models import Payment, PaymentAllocation
from .policies import validate_cash_payment

from receipts.services import issue_receipt
from .ledger_services import post_payment_collection


@transaction.atomic
def record_cash_payment(
    *,
    payer,
    assessment,
    amount,
    payment_date,
    received_by,
    paid_by_occupant=None,
    reference_number='',
    notes=''
):

    # 1. Lock the assessment to prevent concurrent payments.
    assessment = Assessment.objects.select_for_update().get(pk=assessment.pk)

    # 2. Revalidate the payment rules.
    validate_cash_payment(
        payer=payer,
        assessment=assessment,
        amount=amount,
        paid_by_occupant=paid_by_occupant
    )

    # 3. Record the actual person who paid.
    if paid_by_occupant:

        paid_by_name = ' '.join(
            part
            for part in [
                paid_by_occupant.first_name, paid_by_occupant.middle_name, paid_by_occupant.last_name, paid_by_occupant.suffix,
                ]
            if part
        )

        paid_by_relationship = (paid_by_occupant.relationship_to_awardee)

    else:

        paid_by_name = ' '.join(
            part
            for part in [
                payer.first_name,
                payer.middle_name,
                payer.last_name,
                payer.suffix,
            ]
            if part
        )

        paid_by_relationship = 'Awardee'

    # 4. Create the payment.
    payment = Payment.objects.create(
        property=assessment.property,
        payer=payer,
        received_by=received_by,
        paid_by_occupant=paid_by_occupant,
        paid_by_name=paid_by_name,
        paid_by_relationship=paid_by_relationship,
        amount=amount,
        payment_date=payment_date,
        payment_method='CASH',
        reference_number=reference_number,
        notes=notes,
        status='CONFIRMED'
    )

    # 5. Allocate the entire payment to one assessment.
    PaymentAllocation.objects.create(
        payment=payment,
        assessment=assessment,
        amount=amount
    )

    # 6. Generate the HOA's internal payment record.
    issue_receipt(payment)

    # 7. Record the financial ledger credit.
    post_payment_collection(payment, received_by)

    return payment