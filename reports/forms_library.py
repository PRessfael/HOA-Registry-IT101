FORM_DEFINITIONS = {
    'member-registration': {
        'title': 'Member Registration Form',
        'description': 'Record a new HOA member.',
        'model_key': 'member',
        'online_path': '/members/add/',
        'sections': [
            ('Personal Information', [
                'First Name',
                'Middle Name',
                'Last Name',
                'Suffix',
                'Contact Number',
                'Email Address',
                'Home Address',
            ]),
            ('Property Information', [
                'Block Number',
                'Lot Number',
                'Relationship to Property',
                'Primary Contact',
            ]),
            ('Office Use', [
                'Date Received',
                'Verified By',
                'Verification Notes',
            ]),
        ],
    },

    'property-registration': {
        'title': 'Property Registration Form',
        'description': 'Record a house or lot in the HOA system.',
        'model_key': 'property',
        'online_path': '/properties/add/',
        'sections': [
            ('Property Information', [
                'Block Number',
                'Lot Number',
                'Property Address',
                'Occupancy Status',
                'Notes',
            ]),
            ('Office Use', [
                'Date Received',
                'Recorded By',
                'Verification Notes',
            ]),
        ],
    },

    'membership-assignment': {
        'title': 'Membership Assignment Form',
        'description': 'Record a member-property relationship.',
        'model_key': 'assignment',
        'online_path': '/properties/',
        'sections': [
            ('Member and Property', [
                'Member Name',
                'Block Number',
                'Lot Number',
                'Relationship',
                'Primary Contact',
            ]),
            ('Assignment Details', [
                'Start Date',
                'End Date',
                'Notes',
            ]),
        ],
    },

    'assessment-request': {
        'title': 'Assessment Request and Record',
        'description': 'Record an assessment and its review.',
        'model_key': 'assessment',
        'online_path': '/assessments/add/',
        'sections': [
            ('Assessment Information', [
                'Block Number',
                'Lot Number',
                'Assessment Category',
                'Amount',
                'Description',
                'Period Start',
                'Period End',
                'Due Date',
            ]),
            ('Review Information', [
                'Status',
                'Created By',
                'Verified By',
                'Verification Date',
                'Verification Notes',
            ]),
        ],
    },

    'payment-record': {
        'title': 'Payment Collection Record',
        'description': (
            'Internal record of a payment received by the HOA. '
            'This is not a tax invoice.'
        ),
        'model_key': 'payment',
        'online_path': '/payments/add/',
        'sections': [
            ('Payment Information', [
                'Payer',
                'Block Number',
                'Lot Number',
                'Amount',
                'Payment Date',
                'Payment Method',
                'Reference Number',
                'Status',
            ]),
            ('Office Use', [
                'Payment ID',
                'Receipt Number',
                'Received By',
                'Void Date',
                'Void Reason',
            ]),
        ],
    },
}


def get_full_name(member):

    parts = [
        member.first_name,
        member.middle_name,
        member.last_name,
        member.suffix,
    ]

    return ' '.join(
        item.strip()
        for item in parts
        if item and item.strip()
    )


def format_record_value(value):

    if value is None or value == '':
        return 'Not recorded'

    from datetime import date, datetime
    from decimal import Decimal

    if isinstance(value, datetime):
        return value.strftime('%d %B %Y %I:%M %p')

    if isinstance(value, date):
        return value.strftime('%d %B %Y')

    if isinstance(value, Decimal):
        return f'PHP {value:,.2f}'

    if isinstance(value, bool):
        return 'Yes' if value else 'No'

    return str(value)


def get_completed_record_sections(form_type, obj):

    if form_type == 'member':

        return [
            ('Personal Information', [
                ('Member ID', obj.pk),
                ('Full Name', get_full_name(obj)),
                ('Contact Number', obj.contact_number),
                ('Email Address', obj.email),
                ('Home Address', obj.address),
                ('Member Status', obj.status),
            ])
        ]

    if form_type == 'property':

        return [
            ('Property Information', [
                ('Property ID', obj.pk),
                ('Block Number', obj.block_number),
                ('Lot Number', obj.lot_number),
                ('Address', obj.address),
                ('Occupancy Status', obj.occupancy_status),
                ('Notes', obj.notes),
            ])
        ]

    if form_type == 'assignment':

        return [
            ('Assignment Information', [
                ('Assignment ID', obj.pk),
                ('Member', get_full_name(obj.member)),
                ('Block Number', obj.property.block_number),
                ('Lot Number', obj.property.lot_number),
                ('Relationship', obj.relationship),
                ('Primary Contact', obj.is_primary_contact),
                ('Start Date', obj.start_date),
                ('End Date', obj.end_date),
                ('Notes', obj.notes),
            ])
        ]

    if form_type == 'assessment':

        return [
            ('Assessment Information', [
                ('Assessment ID', obj.pk),
                ('Property', (
                    f'Block {obj.property.block_number}, '
                    f'Lot {obj.property.lot_number}'
                )),
                ('Category', obj.category.name),
                ('Amount', obj.amount),
                ('Description', obj.description),
                ('Period Start', obj.period_start),
                ('Period End', obj.period_end),
                ('Due Date', obj.due_date),
                ('Status', obj.status),
            ]),
            ('Review Information', [
                ('Created By', obj.created_by),
                ('Verified By', obj.verified_by),
                ('Verified At', obj.verified_at),
                ('Verification Notes', obj.verification_notes),
            ])
        ]

    if form_type == 'payment':

        from receipts.models import Receipt

        receipt_number = Receipt.objects.filter(
            payment=obj
        ).values_list(
            'receipt_number',
            flat=True
        ).first()

        received_by = (
            obj.received_by.get_full_name()
            or obj.received_by.username
            if obj.received_by else 'Not recorded'
        )

        return [
            ('Payment Information', [
                ('Payment ID', obj.pk),
                ('Payer', get_full_name(obj.payer)),
                ('Property', (
                    f'Block {obj.property.block_number}, '
                    f'Lot {obj.property.lot_number}'
                )),
                ('Amount', obj.amount),
                ('Payment Date', obj.payment_date),
                ('Payment Method', obj.payment_method),
                ('Reference Number', obj.reference_number),
                ('Status', obj.status),
                ('Receipt Number', receipt_number),
                ('Received By', received_by),
            ]),
            ('Void Information', [
                ('Voided By', obj.voided_by),
                ('Voided At', obj.voided_at),
                ('Void Reason', obj.void_reason),
            ])
        ]

    raise ValueError('Unsupported record type.')