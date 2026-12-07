from datetime import date, datetime, time
from decimal import Decimal
from functools import wraps
from io import BytesIO
from xml.sax.saxutils import escape

import xlsxwriter

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from reportlab.lib import colors
from reportlab.lib.pagesizes import legal, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .additional_export_services import get_additional_report


def staff_report_required(view_func):

    @login_required(login_url='/')
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_staff:
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


def prepare_report(request, report_type):

    if report_type not in [
        'property-register',
        'assessment-register',
        'outstanding-balances',
        'collection-register',
        #'financial-ledger',
    ]:
        return None, 'Unknown report type.'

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

    if report_type == 'financial-ledger':
        if not start_date or not end_date:
            return None, ('Financial ledger reports require both start and end dates.')

    try:
        report = get_additional_report(report_type, start_date, end_date)

    except ValueError as error:
        return None, str(error)

    return report, None


# ==========================================
# PRINT VIEW
# ==========================================

@staff_report_required
@require_GET
def additional_report_print(request, report_type):

    report, error = prepare_report(request, report_type)

    if error:
        return HttpResponseBadRequest(error)

    return render(
        request,
        'reports/additional_report_print.html',
        {'report': report}
    )


# ==========================================
# EXCEL VIEW
# ==========================================

@staff_report_required
@require_GET
def additional_report_excel(request, report_type):

    report, error = prepare_report(request, report_type)

    if error:
        return HttpResponseBadRequest(error)

    output = BytesIO()

    workbook = xlsxwriter.Workbook(
        output,
        {'in_memory': True}
    )

    title_format = workbook.add_format({
        'bold': True,
        'font_size': 16,
    })

    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#D9EAF7',
        'border': 1,
        'text_wrap': True,
    })

    amount_format = workbook.add_format({
        'num_format': '#,##0.00',
    })

    date_format = workbook.add_format({
        'num_format': 'dd-mmm-yyyy',
    })

    worksheet = workbook.add_worksheet('Report')

    worksheet.merge_range(
        0,
        0,
        0,
        len(report['columns']) - 1,
        report['title'],
        title_format
    )

    for index, item in enumerate(report['summary']):

        worksheet.write(
            1,
            index * 2,
            item['label']
        )

        value = item['value']

        if isinstance(value, Decimal):
            worksheet.write_number(
                1,
                index * 2 + 1,
                float(value),
                amount_format
            )
        else:
            worksheet.write(
                1,
                index * 2 + 1,
                value
            )

    header_row = 3

    for col, column in enumerate(report['columns']):

        worksheet.write(
            header_row,
            col,
            column['label'],
            header_format
        )

        worksheet.set_column(
            col,
            col,
            column['width']
        )

    for row_index, row in enumerate(
        report['rows'],
        start=header_row + 1
    ):

        for col_index, value in enumerate(row['cells']):

            if value is None or value == '':
                worksheet.write_blank(
                    row_index,
                    col_index,
                    None
                )

            elif isinstance(value, datetime):
                worksheet.write_datetime(
                    row_index,
                    col_index,
                    value,
                    date_format
                )

            elif isinstance(value, date):
                worksheet.write_datetime(
                    row_index,
                    col_index,
                    datetime.combine(value, time.min),
                    date_format
                )

            elif isinstance(value, Decimal):
                worksheet.write_number(
                    row_index,
                    col_index,
                    float(value),
                    amount_format
                )

            elif isinstance(value, (int, float)):
                worksheet.write_number(
                    row_index,
                    col_index,
                    value
                )

            else:
                worksheet.write(
                    row_index,
                    col_index,
                    str(value)
                )

    worksheet.autofilter(
        header_row,
        0,
        header_row + len(report['rows']),
        len(report['columns']) - 1
    )

    worksheet.freeze_panes(header_row + 1, 0)

    workbook.close()

    output.seek(0)

    filename = f"hoa_{report_type}.xlsx"

    response = HttpResponse(
        output.read(),
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{filename}"'
    )

    return response


# ==========================================
# PDF VIEW
# ==========================================

@staff_report_required
@require_GET
def additional_report_pdf(request, report_type):

    report, error = prepare_report(request, report_type)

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

    small_style = ParagraphStyle(
        'AdditionalReportSmall',
        parent=styles['Normal'],
        fontSize=7,
        leading=8,
    )

    header_style = ParagraphStyle(
        'AdditionalReportHeader',
        parent=small_style,
        fontName='Helvetica-Bold',
        textColor=colors.white,
    )

    elements = [
        Paragraph(
            escape(report['title']),
            title_style
        ),
        Paragraph(
            'Internal HOA administrative report',
            styles['Normal']
        ),
        Spacer(1, 5 * mm)
    ]

    for item in report['summary']:

        elements.append(
            Paragraph(
                (
                    f"<b>{escape(item['label'])}:</b> "
                    f"{escape(str(item['value']))}"
                ),
                styles['Normal']
            )
        )

    elements.append(Spacer(1, 5 * mm))

    headers = [
        Paragraph(escape(column['label']), header_style)
        for column in report['columns']
    ]

    table_data = [headers]

    for row in report['rows']:

        cells = []

        for value in row['cells']:

            if isinstance(value, Decimal):
                display_value = f'{value:,.2f}'

            elif isinstance(value, (date, datetime)):
                display_value = value.strftime('%d %b %Y')

            else:
                display_value = str(value) if value is not None else ''

            cells.append(
                Paragraph(
                    escape(display_value),
                    small_style
                )
            )

        table_data.append(cells)

    available_width = page_size[0] - 20 * mm

    total_weight = sum(
        column['width']
        for column in report['columns']
    )

    column_widths = [
        available_width * column['width'] / total_weight
        for column in report['columns']
    ]

    table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1
    )

    table.setStyle(TableStyle([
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

    elements.append(table)

    document.build(elements)

    output.seek(0)

    filename = f"hoa_{report_type}.pdf"

    response = HttpResponse(
        output.read(),
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{filename}"'
    )

    return response