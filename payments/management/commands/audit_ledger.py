
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db.models import Sum

from assessments.models import Assessment
from properties.models import MembershipAssignment

from payments.models import (
    AccountLedgerEntry,
    Payment,
    PaymentAllocation,
    FinancialAdjustment,
)


ZERO = Decimal('0.00')


class Command(BaseCommand):

    help = (
        'Read-only audit of HOA financial ledger consistency. '
        'Does not create, modify, or delete records.'
    )

    def handle(self, *args, **options):

        issues = {
            'ERROR': [],
            'WARNING': [],
            'REVIEW': [],
        }

        counts = {
            'assessments': 0,
            'payments': 0,
            'adjustments': 0,
            'ledger_entries': 0,
        }

        def report(level, message):
            issues[level].append(message)

            if level == 'ERROR':
                self.stderr.write(
                    self.style.ERROR(f'ERROR: {message}')
                )

            elif level == 'WARNING':
                self.stdout.write(
                    self.style.WARNING(f'WARNING: {message}')
                )

            else:
                self.stdout.write(
                    self.style.NOTICE(f'REVIEW: {message}')
                )

        # ==========================================
        # 1. ASSESSMENT AUDIT
        # ==========================================

        self.stdout.write('\nAuditing assessments...')

        assessments = Assessment.objects.all().iterator()

        for assessment in assessments:

            counts['assessments'] += 1

            charge_key = (
                f'ASSESSMENT:{assessment.pk}:CHARGE'
            )

            cancellation_key = (
                f'ASSESSMENT:{assessment.pk}:CANCELLATION'
            )

            charge = AccountLedgerEntry.objects.filter(
                source_key=charge_key
            ).first()

            cancellation = AccountLedgerEntry.objects.filter(
                source_key=cancellation_key
            ).first()

            if assessment.status == 'VERIFIED':

                if not charge:
                    report(
                        'WARNING',
                        f'Assessment {assessment.pk} is VERIFIED '
                        'but has no ledger charge.'
                    )

                    continue

                if charge.entry_type != 'DEBIT':
                    report(
                        'ERROR',
                        f'Assessment {assessment.pk} has an '
                        'incorrect charge entry type.'
                    )

                if charge.amount != assessment.amount:
                    report(
                        'ERROR',
                        f'Assessment {assessment.pk} amount does '
                        'not match its ledger charge.'
                    )

                if charge.assessment_id != assessment.pk:
                    report(
                        'ERROR',
                        f'Assessment {assessment.pk} has an '
                        'incorrect ledger relationship.'
                    )

                # Check historical awardee ownership.
                active_assignments = MembershipAssignment.objects.filter(
                    property=assessment.property,
                    relationship__in=['AWARDEE', 'OWNER'],
                    start_date__lte=charge.effective_date,
                ).filter(
                    end_date__isnull=True
                ) | MembershipAssignment.objects.filter(
                    property=assessment.property,
                    relationship__in=['AWARDEE', 'OWNER'],
                    start_date__lte=charge.effective_date,
                    end_date__gte=charge.effective_date,
                )

                if active_assignments.count() != 1:
                    report(
                        'REVIEW',
                        f'Assessment {assessment.pk}: Could not '
                        'uniquely identify historical awardee.'
                    )

                elif active_assignments.first().member_id != charge.awardee_id:
                    report(
                        'ERROR',
                        f'Assessment {assessment.pk} charge is '
                        'assigned to the wrong historical awardee.'
                    )

            elif assessment.status == 'CANCELLED':

                if not charge:
                    report(
                        'WARNING',
                        f'Cancelled assessment {assessment.pk} '
                        'has no original charge to reconcile.'
                    )

                elif not cancellation:
                    report(
                        'WARNING',
                        f'Cancelled assessment {assessment.pk} '
                        'is missing its cancellation reversal.'
                    )

                else:

                    if charge.entry_type != 'DEBIT':
                        report(
                            'ERROR',
                            f'Assessment {assessment.pk} original '
                            'charge must be a DEBIT.'
                        )

                    if cancellation.entry_type != 'CREDIT':
                        report(
                            'ERROR',
                            f'Assessment {assessment.pk} cancellation '
                            'must be a CREDIT.'
                        )

                    if charge.amount != cancellation.amount:
                        report(
                            'ERROR',
                            f'Assessment {assessment.pk} cancellation '
                            'does not fully reverse its charge.'
                        )

                    if charge.awardee_id != cancellation.awardee_id:
                        report(
                            'ERROR',
                            f'Assessment {assessment.pk} charge and '
                            'cancellation have different awardees.'
                        )

            elif assessment.status in ['VOID', 'REJECTED']:

                if charge:
                    report(
                        'REVIEW',
                        f'Assessment {assessment.pk} has status '
                        f'{assessment.status} but has a ledger charge. '
                        'Check its historical treatment.'
                    )

        # ==========================================
        # 2. PAYMENT AUDIT
        # ==========================================

        self.stdout.write('\nAuditing payments...')

        payments = Payment.objects.all().iterator()

        for payment in payments:

            counts['payments'] += 1

            if payment.status == 'VOID':
                report(
                    'REVIEW',
                    f'Payment {payment.pk} is a legacy VOID payment. '
                    'Review before reconstructing its ledger history.'
                )
                continue

            if payment.status != 'CONFIRMED':
                continue

            allocations = list(
                PaymentAllocation.objects.filter(
                    payment=payment
                )
            )

            if not allocations:
                report(
                    'ERROR',
                    f'Confirmed payment {payment.pk} has no allocation.'
                )
                continue

            allocation_total = sum(
                (allocation.amount for allocation in allocations),
                ZERO,
            )

            if allocation_total != payment.amount:
                report(
                    'ERROR',
                    f'Payment {payment.pk} allocation total '
                    f'({allocation_total}) differs from payment '
                    f'amount ({payment.amount}).'
                )

            if len(allocations) != 1:
                report(
                    'REVIEW',
                    f'Payment {payment.pk} has {len(allocations)} '
                    'allocations. Current HOA rules require one '
                    'payment to settle one assessment.'
                )

            for allocation in allocations:

                entry_key = (
                    f'PAYMENT:{payment.pk}:'
                    f'ALLOCATION:{allocation.pk}'
                )

                entry = AccountLedgerEntry.objects.filter(
                    source_key=entry_key
                ).first()

                if not entry:
                    report(
                        'WARNING',
                        f'Payment {payment.pk}, allocation '
                        f'{allocation.pk}, has no ledger entry.'
                    )
                    continue

                if entry.entry_type != 'CREDIT':
                    report(
                        'ERROR',
                        f'Payment {payment.pk} ledger entry '
                        'must be a CREDIT.'
                    )

                if entry.amount != allocation.amount:
                    report(
                        'ERROR',
                        f'Payment {payment.pk} ledger amount '
                        'does not match its allocation.'
                    )

                if entry.property_id != payment.property_id:
                    report(
                        'ERROR',
                        f'Payment {payment.pk} ledger property '
                        'does not match its payment.'
                    )

                # An heir/successor may be the current payer for an
                # assessment originally charged to another awardee.
                # The client's liability-transfer policy is unresolved.
                original_charge = AccountLedgerEntry.objects.filter(
                    source_key=(
                        f'ASSESSMENT:{allocation.assessment_id}:CHARGE'
                    )
                ).first()

                if (
                    original_charge
                    and original_charge.awardee_id != entry.awardee_id
                ):
                    report(
                        'REVIEW',
                        f'Payment {payment.pk} and its original '
                        f'assessment charge have different awardees. '
                        'Confirm the succession/debt-transfer policy.'
                    )

        # ==========================================
        # 3. ADJUSTMENT AUDIT
        # ==========================================

        self.stdout.write('\nAuditing financial adjustments...')

        adjustments = FinancialAdjustment.objects.all().iterator()

        for adjustment in adjustments:

            counts['adjustments'] += 1

            entry = AccountLedgerEntry.objects.filter(
                adjustment=adjustment
            ).first()

            expects_entry = (
                adjustment.status in ['APPROVED', 'COMPLETED']
                and adjustment.kind != 'REFUND'
            ) or (
                adjustment.status == 'COMPLETED'
                and adjustment.kind == 'REFUND'
            )

            if expects_entry and not entry:
                report(
                    'WARNING',
                    f'Adjustment {adjustment.pk} is approved/completed '
                    'but has no ledger entry.'
                )

                continue

            if not expects_entry and entry:
                report(
                    'ERROR',
                    f'Adjustment {adjustment.pk} has a ledger entry '
                    f'while its status is {adjustment.status}.'
                )

                continue

            if entry:

                if entry.amount != adjustment.amount:
                    report(
                        'ERROR',
                        f'Adjustment {adjustment.pk} ledger amount '
                        'does not match its adjustment.'
                    )

                if entry.entry_type != adjustment.entry_type:
                    report(
                        'ERROR',
                        f'Adjustment {adjustment.pk} has an '
                        'incorrect ledger direction.'
                    )

                if entry.awardee_id != adjustment.awardee_id:
                    report(
                        'ERROR',
                        f'Adjustment {adjustment.pk} ledger awardee '
                        'does not match its adjustment.'
                    )

                if adjustment.kind == 'REFUND':

                    if entry.source_type != 'REFUND':
                        report(
                            'ERROR',
                            f'Refund adjustment {adjustment.pk} '
                            'has an incorrect source type.'
                        )

                    if entry.entry_type != 'DEBIT':
                        report(
                            'ERROR',
                            f'Refund adjustment {adjustment.pk} '
                            'must be a DEBIT.'
                        )

        # ==========================================
        # 4. LEDGER TOTALS
        # ==========================================

        self.stdout.write('\nCalculating ledger totals...')

        counts['ledger_entries'] = AccountLedgerEntry.objects.count()

        debit_total = AccountLedgerEntry.objects.filter(
            entry_type='DEBIT'
        ).aggregate(total=Sum('amount'))['total'] or ZERO

        credit_total = AccountLedgerEntry.objects.filter(
            entry_type='CREDIT'
        ).aggregate(total=Sum('amount'))['total'] or ZERO

        net_balance = debit_total - credit_total

        # ==========================================
        # 5. SUMMARY
        # ==========================================

        self.stdout.write('\n' + '=' * 45)
        self.stdout.write('HOA FINANCIAL LEDGER AUDIT')
        self.stdout.write('=' * 45)

        self.stdout.write(
            f"Assessments checked: {counts['assessments']}"
        )

        self.stdout.write(
            f"Payments checked: {counts['payments']}"
        )

        self.stdout.write(
            f"Adjustments checked: {counts['adjustments']}"
        )

        self.stdout.write(
            f"Ledger entries: {counts['ledger_entries']}"
        )

        self.stdout.write('-' * 45)

        self.stdout.write(f'Debit total:  {debit_total}')
        self.stdout.write(f'Credit total: {credit_total}')
        self.stdout.write(f'Net balance:  {net_balance}')

        self.stdout.write('-' * 45)

        for level in ['ERROR', 'WARNING', 'REVIEW']:

            self.stdout.write(
                f'{level}: {len(issues[level])}'
            )

        self.stdout.write('=' * 45)

        if issues['ERROR']:
            self.stdout.write(
                self.style.ERROR(
                    'AUDIT RESULT: ISSUES FOUND. '
                    'Do not run ledger backfill yet.'
                )
            )

        elif issues['WARNING'] or issues['REVIEW']:
            self.stdout.write(
                self.style.WARNING(
                    'AUDIT RESULT: REVIEW REQUIRED. '
                    'Resolve missing entries and historical questions '
                    'before backfill.'
                )
            )

        else:
            self.stdout.write(
                self.style.SUCCESS(
                    'AUDIT RESULT: NO INCONSISTENCIES DETECTED.'
                )
            )

        self.stdout.write(
            '\nThis command is READ-ONLY. No database records were changed.'
        )
