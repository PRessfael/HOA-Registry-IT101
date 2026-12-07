from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum

from properties.models import Property, MembershipAssignment
from assessments.models import Assessment
from payments.models import Payment, PaymentAllocation
from receipts.models import Receipt
from .financial_ledger_services import get_financial_ledger_report

ZERO = Decimal('0.00')


def member_name(member):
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


def get_confirmed_payment_totals():

    allocations = (
        PaymentAllocation.objects
        .filter(payment__status='CONFIRMED')
        .values('assessment_id')
        .annotate(total=Sum('amount'))
    )

    return {
        item['assessment_id']: item['total']
        for item in allocations
    }


# ==========================================
# PROPERTY REGISTER
# ==========================================

def get_property_register_report():

    properties = Property.objects.all().order_by(
        'block_number',
        'lot_number'
    )

    assignments = (
        MembershipAssignment.objects
        .filter(end_date__isnull=True)
        .select_related('member', 'property')
    )

    assignments_by_property = defaultdict(list)

    for assignment in assignments:
        assignments_by_property[assignment.property_id].append(
            assignment
        )

    columns = [
        {'key': 'block', 'label': 'Block', 'width': 12},
        {'key': 'lot', 'label': 'Lot', 'width': 12},
        {'key': 'occupancy', 'label': 'Occupancy', 'width': 16},
        {'key': 'member', 'label': 'Assigned Member', 'width': 26},
        {'key': 'contact', 'label': 'Contact Number', 'width': 18},
        {'key': 'relationship', 'label': 'Relationship', 'width': 18},
        {'key': 'primary', 'label': 'Primary Contact', 'width': 16},
        {'key': 'address', 'label': 'Address', 'width': 30},
    ]

    rows = []

    for property_obj in properties:

        current_assignments = assignments_by_property.get(
            property_obj.pk,
            []
        )

        # Show vacant or unassigned properties too.
        if not current_assignments:

            rows.append({
                'cells': [
                    property_obj.block_number,
                    property_obj.lot_number,
                    property_obj.occupancy_status,
                    '',
                    '',
                    '',
                    '',
                    property_obj.address or '',
                ]
            })

            continue

        for assignment in current_assignments:

            rows.append({
                'cells': [
                    property_obj.block_number,
                    property_obj.lot_number,
                    property_obj.occupancy_status,
                    member_name(assignment.member),
                    assignment.member.contact_number,
                    assignment.relationship,
                    (
                        'Yes'
                        if assignment.is_primary_contact
                        else 'No'
                    ),
                    property_obj.address or '',
                ]
            })

    return {
        'report_type': 'property-register',
        'title': 'HOA Property Register',
        'date_filter': False,
        'columns': columns,
        'rows': rows,
        'summary': [
            {
                'label': 'Total properties',
                'value': properties.count()
            },
            {
                'label': 'Active assignments',
                'value': assignments.count()
            }
        ]
    }


# ==========================================
# ASSESSMENT REGISTER
# ==========================================

def get_assessment_register_report(start_date=None, end_date=None):

    assessments = Assessment.objects.select_related(
        'property',
        'category',
        'created_by',
        'verified_by'
    ).order_by('-due_date')

    # These filters apply to the assessment due date.
    if start_date:
        assessments = assessments.filter(
            due_date__gte=start_date
        )

    if end_date:
        assessments = assessments.filter(
            due_date__lte=end_date
        )

    paid_totals = get_confirmed_payment_totals()

    columns = [
        {'key': 'id', 'label': 'Assessment ID', 'width': 12},
        {'key': 'block', 'label': 'Block', 'width': 12},
        {'key': 'lot', 'label': 'Lot', 'width': 12},
        {'key': 'category', 'label': 'Category', 'width': 22},
        {'key': 'description', 'label': 'Description', 'width': 30},
        {'key': 'period', 'label': 'Assessment Period', 'width': 25},
        {'key': 'due', 'label': 'Due Date', 'width': 16},
        {'key': 'amount', 'label': 'Amount (PHP)', 'width': 17},
        {'key': 'paid', 'label': 'Total Paid (PHP)', 'width': 17},
        {'key': 'balance', 'label': 'Balance (PHP)', 'width': 17},
        {'key': 'status', 'label': 'Status', 'width': 15},
    ]

    rows = []

    total_amount = ZERO
    total_paid = ZERO
    total_balance = ZERO

    for assessment in assessments:

        paid = paid_totals.get(assessment.pk, ZERO)

        # Only verified assessments are treated as collectible.
        if assessment.status == 'VERIFIED':
            balance = max(assessment.amount - paid, ZERO)
        else:
            balance = None

        total_amount += assessment.amount
        total_paid += paid

        if balance is not None:
            total_balance += balance

        period = ''

        if assessment.period_start:
            period = str(assessment.period_start)

        if assessment.period_end:
            period += f' to {assessment.period_end}'

        rows.append({
            'cells': [
                assessment.pk,
                assessment.property.block_number,
                assessment.property.lot_number,
                assessment.category.name,
                assessment.description,
                period,
                assessment.due_date,
                assessment.amount,
                paid,
                balance if balance is not None else 'Not collectible',
                assessment.status,
            ]
        })

    return {
        'report_type': 'assessment-register',
        'title': 'HOA Assessment Register',
        'date_filter': True,
        'date_filter_label': 'Assessment due date',
        'columns': columns,
        'rows': rows,
        'summary': [
            {
                'label': 'Assessments',
                'value': assessments.count()
            },
            {
                'label': 'Assessment amounts (PHP)',
                'value': total_amount
            },
            {
                'label': 'Confirmed payments (PHP)',
                'value': total_paid
            },
            {
                'label': 'Verified outstanding balances (PHP)',
                'value': total_balance
            }
        ]
    }


# ==========================================
# OUTSTANDING BALANCES
# ==========================================

def get_outstanding_balance_report(start_date=None, end_date=None):

    assessments = (
        Assessment.objects
        .filter(status='VERIFIED')
        .select_related('property', 'category')
        .order_by('due_date')
    )

    # Optional filters apply to the assessment due date.
    if start_date:
        assessments = assessments.filter(
            due_date__gte=start_date
        )

    if end_date:
        assessments = assessments.filter(
            due_date__lte=end_date
        )

    paid_totals = get_confirmed_payment_totals()

    columns = [
        {'key': 'assessment', 'label': 'Assessment ID', 'width': 14},
        {'key': 'block', 'label': 'Block', 'width': 12},
        {'key': 'lot', 'label': 'Lot', 'width': 12},
        {'key': 'category', 'label': 'Category', 'width': 24},
        {'key': 'description', 'label': 'Description', 'width': 32},
        {'key': 'due', 'label': 'Due Date', 'width': 16},
        {'key': 'amount', 'label': 'Assessment (PHP)', 'width': 18},
        {'key': 'paid', 'label': 'Paid (PHP)', 'width': 18},
        {'key': 'balance', 'label': 'Outstanding (PHP)', 'width': 20},
    ]

    rows = []

    total_outstanding = ZERO

    for assessment in assessments:

        paid = paid_totals.get(assessment.pk, ZERO)

        balance = assessment.amount - paid

        if balance <= ZERO:
            continue

        total_outstanding += balance

        rows.append({
            'cells': [
                assessment.pk,
                assessment.property.block_number,
                assessment.property.lot_number,
                assessment.category.name,
                assessment.description,
                assessment.due_date,
                assessment.amount,
                paid,
                balance,
            ]
        })

    return {
        'report_type': 'outstanding-balances',
        'title': 'HOA Outstanding Balances',
        'date_filter': True,
        'date_filter_label': 'Assessment due date',
        'columns': columns,
        'rows': rows,
        'summary': [
            {
                'label': 'Outstanding assessments',
                'value': len(rows)
            },
            {
                'label': 'Total outstanding (PHP)',
                'value': total_outstanding
            }
        ]
    }


# ==========================================
# COLLECTION REGISTER
# ==========================================

def get_collection_register_report(start_date=None, end_date=None):

    payments = Payment.objects.select_related(
        'payer',
        'property',
        'received_by'
    ).order_by('-payment_date', '-pk')

    if start_date:
        payments = payments.filter(
            payment_date__gte=start_date
        )

    if end_date:
        payments = payments.filter(
            payment_date__lte=end_date
        )

    receipt_numbers = dict(
        Receipt.objects.values_list(
            'payment_id',
            'receipt_number'
        )
    )

    columns = [
        {'key': 'id', 'label': 'Payment ID', 'width': 12},
        {'key': 'date', 'label': 'Payment Date', 'width': 17},
        {'key': 'receipt', 'label': 'Receipt Number', 'width': 24},
        {'key': 'payer', 'label': 'Payer', 'width': 24},
        {'key': 'block', 'label': 'Block', 'width': 12},
        {'key': 'lot', 'label': 'Lot', 'width': 12},
        {'key': 'method', 'label': 'Method', 'width': 15},
        {'key': 'reference', 'label': 'Reference', 'width': 22},
        {'key': 'amount', 'label': 'Amount (PHP)', 'width': 17},
        {'key': 'status', 'label': 'Status', 'width': 15},
        {'key': 'received_by', 'label': 'Received By', 'width': 22},
    ]

    rows = []

    confirmed_total = ZERO
    voided_total = ZERO

    for payment in payments:

        amount = payment.amount

        if payment.status == 'CONFIRMED':
            confirmed_total += amount

        elif payment.status == 'VOID':
            voided_total += amount

        received_by = ''

        if payment.received_by:
            received_by = (
                payment.received_by.get_full_name()
                or payment.received_by.username
            )

        rows.append({
            'cells': [
                payment.pk,
                payment.payment_date,
                receipt_numbers.get(payment.pk, ''),
                member_name(payment.payer),
                payment.property.block_number,
                payment.property.lot_number,
                payment.payment_method,
                payment.reference_number or '',
                amount,
                payment.status,
                received_by,
            ]
        })

    return {
        'report_type': 'collection-register',
        'title': 'HOA Collection Register',
        'date_filter': True,
        'date_filter_label': 'Payment date',
        'columns': columns,
        'rows': rows,
        'summary': [
            {
                'label': 'Payment records',
                'value': len(rows)
            },
            {
                'label': 'Confirmed collections (PHP)',
                'value': confirmed_total
            },
            {
                'label': 'Voided payments (PHP)',
                'value': voided_total
            }
        ]
    }


# ==========================================
# REPORT DIRECTORY
# ==========================================

def get_additional_report(report_type, start_date=None, end_date=None):

    report_functions = {
        'property-register': get_property_register_report,
        'assessment-register': get_assessment_register_report,
        'outstanding-balances': get_outstanding_balance_report,
        'collection-register': get_collection_register_report,
        'financial-ledger': get_financial_ledger_report,
    }

    report_function = report_functions.get(report_type)

    if report_function is None:
        raise ValueError('Unknown report type.')

    return report_function(start_date, end_date) if report_type != 'property-register' else report_function()