from collections import defaultdict
from decimal import Decimal

from payments.models import AccountLedgerEntry


ZERO = Decimal('0.00')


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


def get_financial_ledger_report(start_date, end_date):

    entries = (
        AccountLedgerEntry.objects
        .select_related(
            'awardee',
            'property',
            'category'
        )
        .filter(
            effective_date__lte=end_date
        )
        .order_by('effective_date', 'pk')
    )

    opening_entries = entries.filter(
        effective_date__lt=start_date
    )

    period_entries = entries.filter(
        effective_date__gte=start_date
    )

    groups = {}

    def get_group(entry):

        category_id = entry.category_id

        key = (
            entry.awardee_id,
            entry.property_id,
            category_id,
        )

        if key not in groups:

            groups[key] = {
                'awardee': get_member_name(entry.awardee),
                'block': entry.property.block_number,
                'lot': entry.property.lot_number,
                'category': (
                    entry.category.name
                    if entry.category
                    else 'General / Opening Balance'
                ),
                'opening': ZERO,
                'charges': ZERO,
                'collections': ZERO,
                'debit_adjustments': ZERO,
                'credit_adjustments': ZERO,
                'ending': ZERO,
            }

        return groups[key]

    # --------------------------------------
    # OPENING BALANCE
    # --------------------------------------

    for entry in opening_entries:

        row = get_group(entry)

        if entry.entry_type == 'DEBIT':
            row['opening'] += entry.amount

        else:
            row['opening'] -= entry.amount

    # --------------------------------------
    # CURRENT PERIOD ACTIVITY
    # --------------------------------------

    total_charges = ZERO
    total_collections = ZERO
    total_debit_adjustments = ZERO
    total_credit_adjustments = ZERO

    for entry in period_entries:

        row = get_group(entry)

        if (
            entry.source_type == 'ASSESSMENT'
            and entry.entry_type == 'DEBIT'
        ):

            row['charges'] += entry.amount
            total_charges += entry.amount

        elif (
            entry.source_type == 'PAYMENT'
            and entry.entry_type == 'CREDIT'
        ):

            row['collections'] += entry.amount
            total_collections += entry.amount

        elif entry.entry_type == 'DEBIT':

            row['debit_adjustments'] += entry.amount
            total_debit_adjustments += entry.amount

        elif entry.entry_type == 'CREDIT':

            row['credit_adjustments'] += entry.amount
            total_credit_adjustments += entry.amount

    # --------------------------------------
    # ENDING BALANCE
    # --------------------------------------

    report_rows = []

    total_opening = ZERO
    total_ending = ZERO

    for row in groups.values():

        row['ending'] = (
            row['opening']
            + row['charges']
            + row['debit_adjustments']
            - row['collections']
            - row['credit_adjustments']
        )

        total_opening += row['opening']
        total_ending += row['ending']

        report_rows.append({
            'cells': [
                row['awardee'],
                row['block'],
                row['lot'],
                row['category'],
                row['opening'],
                row['charges'],
                row['collections'],
                row['debit_adjustments'],
                row['credit_adjustments'],
                row['ending'],
            ]
        })

    report_rows.sort(
        key=lambda row: (
            str(row['cells'][0]).lower(),
            str(row['cells'][1]),
            str(row['cells'][2]),
            str(row['cells'][3]).lower()
        )
    )

    columns = [
        {'key': 'awardee', 'label': 'Awardee', 'width': 25},
        {'key': 'block', 'label': 'Block', 'width': 12},
        {'key': 'lot', 'label': 'Lot', 'width': 12},
        {'key': 'category', 'label': 'Assessment Category', 'width': 25},
        {'key': 'opening', 'label': 'Opening Balance', 'width': 18},
        {'key': 'charges', 'label': 'Charges', 'width': 18},
        {'key': 'collections', 'label': 'Collections', 'width': 18},
        {'key': 'debit_adjustments', 'label': 'Debit Adjustments', 'width': 19},
        {'key': 'credit_adjustments', 'label': 'Credit Adjustments', 'width': 19},
        {'key': 'ending', 'label': 'Ending Balance', 'width': 18},
    ]

    net_adjustments = (
        total_debit_adjustments
        - total_credit_adjustments
    )

    return {
        'report_type': 'financial-ledger',
        'title': 'HOA Financial Ledger Report',
        'date_filter': True,
        'date_filter_label': 'Ledger effective date',
        'columns': columns,
        'rows': report_rows,
        'summary': [
            {
                'label': 'Opening Balance (PHP)',
                'value': total_opening
            },
            {
                'label': 'Assessment Charges (PHP)',
                'value': total_charges
            },
            {
                'label': 'Collections (PHP)',
                'value': total_collections
            },
            {
                'label': 'Net Adjustments (PHP)',
                'value': net_adjustments
            },
            {
                'label': 'Ending Balance (PHP)',
                'value': total_ending
            }
        ],
        'start_date': start_date,
        'end_date': end_date,
    }