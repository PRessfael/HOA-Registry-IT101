from django.core.management.base import BaseCommand

from assessments.models import Assessment
from payments.models import Payment

from payments.ledger_services import (
    post_assessment_charge,
    post_payment_collection
)


class Command(BaseCommand):

    help = 'Create ledger entries for existing verified assessments and confirmed payments.'

    def handle(self, *args, **options):

        assessment_count = 0
        payment_count = 0
        skipped = 0

        for assessment in Assessment.objects.filter(
            status='VERIFIED'
        ).iterator():

            try:

                recorded_by = (
                    assessment.verified_by
                    or assessment.created_by
                )

                if recorded_by is None:
                    skipped += 1
                    continue

                post_assessment_charge(
                    assessment,
                    recorded_by
                )

                assessment_count += 1

            except Exception as error:

                skipped += 1

                self.stderr.write(
                    f'Assessment {assessment.pk}: {error}'
                )

        for payment in Payment.objects.filter(
            status='CONFIRMED'
        ).iterator():

            try:

                if payment.received_by is None:
                    skipped += 1
                    continue

                post_payment_collection(
                    payment,
                    payment.received_by
                )

                payment_count += 1

            except Exception as error:

                skipped += 1

                self.stderr.write(
                    f'Payment {payment.pk}: {error}'
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Assessment entries processed: {assessment_count}\n'
                f'Payment entries processed: {payment_count}\n'
                f'Skipped or unresolved records: {skipped}'
            )
        )