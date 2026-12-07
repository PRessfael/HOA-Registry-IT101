from datetime import datetime, time
from io import BytesIO
from xml.sax.saxutils import escape

import xlsxwriter

from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from reportlab.lib import colors
from reportlab.lib.pagesizes import legal, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .export_services import get_member_lot_payment_report
from .export_config import (
    REPORT_TITLE,
    MEMBER_REPORT_COLUMNS,
    PAYMENT_REPORT_COLUMNS,
)


def get_report_data(request):

    start_value = request.GET.get('start_date', '')
    end_value = request.GET.get('end_date', '')

    start_date = parse_date(start_value) if start_value else None
    end_date = parse_date(end_value) if end_value else None

    if start_value and start_date is None:
        return None, 'Invalid start date. Use YYYY-MM-DD.'

    if end_value and end_date is None:
        return None, 'Invalid end date. Use YYYY-MM-DD.'

    if start_date and end_date and start_date > end_date:
        return None, 'Start date cannot be later than end date.'

    report = get_member_lot_payment_report(
        start_date=start_date,
        end_date=end_date
    )

    return report, None


# ==========================================
# PRINT-FRIENDLY HTML
# ==========================================

@staff_member_required
@require_GET
def member_lot_payment_print(request):

    report, error = get_report_data(request)

    if error:
        return HttpResponseBadRequest(error)

    return render(request, 'reports/member_lot_payment_print.html', {'report': report})


# ==========================================
# EXCEL EXPORT
# ==========================================

@staff_member_required
@require_GET
def member_lot_payment_excel(request):

    report, error = get_report_data(request)

    if error:
        return HttpResponseBadRequest(error)

    output = BytesIO()

    workbook = xlsxwriter.Workbook(output, {'in_memory': True})

    title_format = workbook.add_format({'bold': True, 'font_size': 16,})

    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#D9EAF7',
        'border': 1,
        'text_wrap': True,
    })

    date_format = workbook.add_format({'num_format': 'dd-mmm-yyyy',})

    amount_format = workbook.add_format({'num_format': '#,##0.00',})

    def create_sheet(sheet_name, title, columns, rows):

        worksheet = workbook.add_worksheet(sheet_name)

        worksheet.merge_range(
            0, 0, 0, len(columns) - 1,
            title,
            title_format
        )

        worksheet.write(1, 0, 'Generated for HOA internal records')

        header_row = 3

        for col_index, (key, label, width) in enumerate(columns):

            worksheet.write(header_row, col_index, label, header_format) 

            worksheet.set_column(col_index, col_index, width)

        for row_index, record in enumerate(rows, start=header_row + 1):

            for col_index, (key, label, width) in enumerate(columns):

                value = record.get(key, '')

                if value is None:
                    value = ''

                if key == 'payment_date' and value:
                    worksheet.write_datetime(
                        row_index,
                        col_index,
                        datetime.combine(value, time.min),
                        date_format
                    )

                elif key == 'amount' and value != '':
                    worksheet.write_number(
                        row_index,
                        col_index,
                        float(value),
                        amount_format
                    )

                else:
                    worksheet.write(row_index, col_index, str(value))

        last_row = header_row + len(rows)

        worksheet.autofilter(header_row, 0, last_row, len(columns) - 1)

        worksheet.freeze_panes(header_row + 1, 0)

        return worksheet

    member_columns = MEMBER_REPORT_COLUMNS
    
    ##= [ 
        ##('member_id', 'Member ID', 12),
        ##('member_name', 'Member Name', 25),
        ##('contact_number', 'Contact Number', 18),
        ##('email', 'Email', 30),
        ##('member_status', 'Status', 15),
        ##('block_number', 'Block', 12),
       ##('lot_number', 'Lot', 12),
        ##('relationship', 'Relationship', 18),
        ##('primary_contact', 'Primary Contact', 18),
    ##]

    payment_columns = PAYMENT_REPORT_COLUMNS
    ##= [
        ##('payment_id', 'Payment ID', 12),
        ##('payment_date', 'Payment Date', 18),
        ##('receipt_number', 'Receipt Number', 24),
        ##('payer_name', 'Payer', 25),
        ##('block_number', 'Block', 12),
        ##('lot_number', 'Lot', 12),
        ##('payment_method', 'Method', 15),
        ##('reference_number', 'Reference', 22),
        ##('amount', 'Amount', 16),
        ##('payment_status', 'Status', 15),
        ##('received_by', 'Received By', 25),
    ##]

    create_sheet('Members and Lots',' HOA Member and Property Register', member_columns, report['member_rows'])

    create_sheet('Payment History', 'HOA Payment History', payment_columns, report['payment_rows'])

    workbook.close()

    output.seek(0)

    response = HttpResponse(
        output.read(),
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

    response['Content-Disposition'] = (
        'attachment; filename="hoa_member_lot_payment_register.xlsx"'
    )

    return response


# ==========================================
# PDF EXPORT
# ==========================================

@staff_member_required
@require_GET
def member_lot_payment_pdf(request):

    report, error = get_report_data(request)

    if error:
        return HttpResponseBadRequest(error)

    output = BytesIO()

    page_size = landscape(legal)

    document = SimpleDocTemplate(
        output,
        pagesize=page_size,
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = styles['Title']

    small_style = ParagraphStyle('SmallTable', parent=styles['Normal'], fontSize = 6, leading = 7,)

    header_style = ParagraphStyle(
        'SmallHeader',
        parent=small_style,
        fontName='Helvetica-Bold',
        textColor=colors.white,
        alignment=TA_CENTER,
    )

    elements = []

    elements.append(
        Paragraph(
            'HOA MEMBER, PROPERTY AND PAYMENT REGISTER',
            title_style
        )
    )

    elements.append(
        Paragraph(
            'Generated for internal HOA records',
            styles['Normal']
        )
    )

    if report['start_date'] or report['end_date']:

        start = report['start_date'] or 'Beginning'
        end = report['end_date'] or 'Present'

        elements.append(
            Paragraph(
                f'Payment period: {start} to {end}',
                styles['Normal']
            )
        )

    summary = report['summary']

    elements.append(
        Paragraph(
            (
                f"Members: {summary['total_members']} | "
                f"Active assignments: {summary['active_assignments']} | "
                f"Payments: {summary['total_payments']}"
            ),
            styles['Normal']
        )
    )

    elements.append(Spacer(1, 5 * mm))

    # MEMBER AND LOT TABLE

    elements.append(
        Paragraph(
            '<b>1. Member and Lot Register</b>',
            styles['Heading2']
        )
    )

    member_headers = [
        label for key, label, width in MEMBER_REPORT_COLUMNS
    ]

    member_values = [
        [
            Paragraph(
                escape(str(row.get(key, '') or '')),
                small_style
            )
            for key, label, width in MEMBER_REPORT_COLUMNS
        ]
        for row in report['member_rows']
    ]

    member_data = [
        [
            Paragraph(label, header_style)
            for label in member_headers
        ]
    ] + member_values

    for row in report['member_rows']:

        values = [
            row['member_id'],
            row['member_name'],
            row['contact_number'],
            row['email'],
            row['member_status'],
            row['block_number'],
            row['lot_number'],
            row['relationship'],
            row['primary_contact'],
        ]

        member_data.append([
            Paragraph(escape(str(value or '')), small_style)
            for value in values
        ])

    member_table = Table(
        member_data,
        repeatRows=1
    )

    member_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
            colors.white,
            colors.whitesmoke
        ]),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
    ]))

    elements.append(member_table)
    elements.append(Spacer(1, 7 * mm))

    # PAYMENT TABLE

    elements.append(
        Paragraph(
            '<b>2. Payment History</b>',
            styles['Heading2']
        )
    )

    payment_headers = [
        'Date',
        'Receipt',
        'Payer',
        'Block',
        'Lot',
        'Method',
        'Reference',
        'Amount',
        'Status',
        'Received By',
    ]

    payment_data = [[
        Paragraph(header, header_style)
        for header in payment_headers
    ]]

    for row in report['payment_rows']:

        values = [
            row['payment_date'],
            row['receipt_number'],
            row['payer_name'],
            row['block_number'],
            row['lot_number'],
            row['payment_method'],
            row['reference_number'],
            f"PHP {row['amount']:,.2f}",
            row['payment_status'],
            row['received_by'],
        ]

        payment_data.append([
            Paragraph(escape(str(value or '')), small_style)
            for value in values
        ])

    payment_table = Table(
        payment_data,
        repeatRows=1
    )

    payment_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
            colors.white,
            colors.whitesmoke
        ]),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
    ]))

    elements.append(payment_table)

    document.build(elements)

    output.seek(0)

    response = HttpResponse(
        output.read(),
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        'attachment; filename="hoa_member_lot_payment_register.pdf"'
    )

    return response