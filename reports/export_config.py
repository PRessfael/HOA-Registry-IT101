REPORT_TITLE = 'HOA Member, Property and Payment Register'

MEMBER_REPORT_COLUMNS = [
    ('member_id', 'Member ID', 12),
    ('member_name', 'Member Name', 25),
    ('contact_number', 'Contact Number', 18),
    ('email', 'Email', 30),
    ('member_status', 'Status', 15),
    ('block_number', 'Block', 12),
    ('lot_number', 'Lot', 12),
    ('relationship', 'Relationship', 18),
    ('primary_contact', 'Primary Contact', 18),
]

PAYMENT_REPORT_COLUMNS = [
    ('payment_id', 'Payment ID', 12),
    ('payment_date', 'Payment Date', 18),
    ('receipt_number', 'Receipt Number', 24),
    ('payer_name', 'Payer', 25),
    ('block_number', 'Block', 12),
    ('lot_number', 'Lot', 12),
    ('payment_method', 'Method', 15),
    ('reference_number', 'Reference', 22),
    ('amount', 'Amount', 16),
    ('payment_status', 'Status', 15),
    ('received_by', 'Received By', 25),
]