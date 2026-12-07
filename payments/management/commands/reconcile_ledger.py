
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from assessments.models import Assessment

from payments.models import (
    AccountLedgerEntry,
    Payment,
    PaymentAllocation,
)

from payments.ledger_services import (
    get_awardee_for_date,
    post_assessment_charge,
    post_payment_collection,
)


class Command(BaseCommand):

    help = (
        'Preview or apply missing ledger entries for verified '
        'assessments and confirmed payments.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Actually create the missing ledger entries.',
        )

    def handle(self, *args, **options):

        apply_changes = options['apply']

        assessment_plan = []
        payment_plan = []
        skipped = []

        self.stdout.write(
            self.style.WARNING(
                '\nHOA LEDGER RECONCILIATION'
            )
        )

        if not apply_changes:
            self.stdout.write(
                'MODE: DRY RUN - NO DATABASE CHANGES\n'
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    'MODE: APPLY - LEDGER ENTRIES WILL BE CREATED\n'
                )
            )

        # ==========================================
        # 1. ASSESSMENT CHARGES
        # ==========================================

        self.stdout.write('\nChecking verified assessments...')

        assessments = Assessment.objects.filter(
            status='VERIFIED'
        ).select_related(
            'property',
            'category',
            'verified_by',
        ).order_by('pk')

        for assessment in assessments:

            source_key = (
                f'ASSESSMENT:{assessment.pk}:CHARGE'
            )

            existing = AccountLedgerEntry.objects.filter(
                source_key=source_key
            ).exists()

            if existing:
                continue

            if assessment.property.title_status != 'TITLED':
                skipped.append(
                    f'Assessment {assessment.pk}: property is not titled.'
                )
                continue

            if not assessment.verified_by_id:
                skipped.append(
                    f'Assessment {assessment.pk}: missing verifier.'
                )
                continue

            effective_date = (
                timezone.localtime(
                    assessment.verified_at
                ).date()
                if assessment.verified_at
                else timezone.localdate()
            )

            try:
                awardee = get_awardee_for_date(
                    assessment.property,
                    effective_date,
                )

            except ValidationError as error:
                skipped.append(
                    f'Assessment {assessment.pk}: '
                    f'{error.messages}'
                )
                continue

            assessment_plan.append({
                'assessment': assessment,
                'awardee': awardee,
                'date': effective_date,
            })

            self.stdout.write(
                f'  ASSESSMENT {assessment.pk} | '
                f'{awardee} | '
                f'{assessment.amount}'
            )

        # ==========================================
        # 2. PAYMENT COLLECTIONS
        # ==========================================

        self.stdout.write('\nChecking confirmed payments...')

        payments = Payment.objects.filter(
            status='CONFIRMED'
        ).select_related(
            'payer',
            'property',
            'received_by',
        ).order_by('pk')

        for payment in payments:

            allocations = list(
                PaymentAllocation.objects.filter(
                    payment=payment
                ).select_related(
                    'assessment',
                    'assessment__property',
                    'assessment__category',
                ).order_by('pk')
            )

            if not allocations:
                skipped.append(
                    f'Payment {payment.pk}: no allocation.'
                )
                continue

            if len(allocations) != 1:
                skipped.append(
                    f'Payment {payment.pk}: multiple allocations '
                    'require manual review.'
                )
                continue

            allocation = allocations[0]
            assessment = allocation.assessment

            if allocation.amount != payment.amount:
                skipped.append(
                    f'Payment {payment.pk}: allocation amount '
                    'does not match payment amount.'
                )
                continue

            if assessment.status != 'VERIFIED':
                skipped.append(
                    f'Payment {payment.pk}: associated assessment '
                    f'is {assessment.status}.'
                )
                continue

            if payment.property_id != assessment.property_id:
                skipped.append(
                    f'Payment {payment.pk}: property mismatch.'
                )
                continue

            if not payment.received_by_id:
                skipped.append(
                    f'Payment {payment.pk}: missing receiving officer.'
                )
                continue

            effective_date = (
                timezone.localtime(
                    assessment.verified_at
                ).date()
                if assessment.verified_at
                else timezone.localdate()
            )

            try:
                historical_awardee = get_awardee_for_date(
                    assessment.property,
                    effective_date,
                )

            except ValidationError as error:
                skipped.append(
                    f'Payment {payment.pk}: '
                    f'{error.messages}'
                )
                continue

            # The client has not approved automatic debt transfer
            # during awardee succession. Do not guess ownership.
            if payment.payer_id != historical_awardee.pk:
                skipped.append(
                    f'Payment {payment.pk}: payer does not match '
                    'the historical awardee. Manual review required.'
                )
                continue

            source_key = (
                f'PAYMENT:{payment.pk}:'
                f'ALLOCATION:{allocation.pk}'
            )

            if AccountLedgerEntry.objects.filter(
                source_key=source_key
            ).exists():
                continue

            payment_plan.append(payment)

            self.stdout.write(
                f'  PAYMENT {payment.pk} | '
                f'{historical_awardee} | '
                f'{allocation.amount}'
            )

        # ==========================================
        # 3. PREVIEW SUMMARY
        # ==========================================

        self.stdout.write('\n' + '=' * 48)

        self.stdout.write(
            f'Missing assessment charges: {len(assessment_plan)}'
        )

        self.stdout.write(
            f'Missing payment collections: {len(payment_plan)}'
        )

        self.stdout.write(
            f'Skipped for review: {len(skipped)}'
        )

        if skipped:
            self.stdout.write('\nRecords requiring review:')

            for message in skipped:
                self.stdout.write(
                    self.style.WARNING(f'  - {message}')
                )

        if not apply_changes:

            self.stdout.write('\n' + '=' * 48)

            self.stdout.write(
                self.style.SUCCESS(
                    'DRY RUN COMPLETE. NO RECORDS WERE MODIFIED.'
                )
            )

            self.stdout.write(
                'Review this output before using --apply.'
            )

            return

        # ==========================================
        # 4. APPLY RECONCILIATION
        # ==========================================

        try:

            with transaction.atomic():

                for item in assessment_plan:

                    post_assessment_charge(
                        item['assessment'],
                        item['assessment'].verified_by,
                    )

                for payment in payment_plan:

                    post_payment_collection(
                        payment,
                        payment.received_by,
                    )

        except Exception as error:

            raise CommandError(
                'Ledger reconciliation failed. '
                f'The transaction was rolled back. Details: {error}'
            ) from error

        self.stdout.write('\n' + '=' * 48)

        self.stdout.write(
            self.style.SUCCESS(
                'LEDGER RECONCILIATION COMPLETED.'
            )
        )

        self.stdout.write(
            f'Assessment charges processed: {len(assessment_plan)}'
        )

        self.stdout.write(
            f'Payment collections processed: {len(payment_plan)}'
        )

        self.stdout.write(
            'Existing entries were preserved.'
        )
