from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from members.models import Member
from properties.models import Property, MembershipAssignment
from assessments.models import Assessment
from payments.models import Payment

from .forms_library import (
    FORM_DEFINITIONS,
    format_record_value,
    get_completed_record_sections,
)


RECORD_MODELS = {
    'member': Member,
    'property': Property,
    'assignment': MembershipAssignment,
    'assessment': Assessment,
    'payment': Payment,
}


def staff_required(view_func):

    @login_required(login_url='/')
    def wrapper(request, *args, **kwargs):

        if not request.user.is_staff:
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


def generate_form_pdf(title, sections, subtitle=''):

    output = BytesIO()

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    heading_style = styles['Title']

    section_style = styles['Heading2']

    normal_style = ParagraphStyle(
        'FormNormal',
        parent=styles['Normal'],
        fontSize=9,
        leading=13,
    )

    story = [
        Paragraph(escape(title), heading_style),
        Spacer(1, 3 * mm),
    ]

    if subtitle:
        story.append(
            Paragraph(escape(subtitle), normal_style)
        )

        story.append(Spacer(1, 5 * mm))

    for section_title, fields in sections:

        story.append(
            Paragraph(
                escape(section_title),
                section_style
            )
        )

        story.append(Spacer(1, 2 * mm))

        table_data = []

        for field in fields:

            if isinstance(field, tuple):

                label, value = field

                display_value = format_record_value(value)

                table_data.append([
                    Paragraph(
                        f'<b>{escape(label)}</b>',
                        normal_style
                    ),
                    Paragraph(
                        escape(display_value).replace(
                            '\n', '<br/>'
                        ),
                        normal_style
                    ),
                ])

            else:

                table_data.append([
                    Paragraph(
                        f'<b>{escape(field)}</b>',
                        normal_style
                    ),
                    Paragraph(
                        '________________________________________________________________<br/><br/>',
                    normal_style
                    ),
                ])

        if table_data:

            table = Table(table_data, colWidths = [55 * mm, 120 * mm], rowHeights = None)

            table.setStyle(TableStyle([
                ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 7),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
                ('BACKGROUND', (0, 0), (0, -1), colors.whitesmoke),
            ]))

            story.append(table)
            story.append(Spacer(1, 5 * mm))

    # Signature area.
    signature_data = [
        ['Prepared by:', 'Verified by:'],
        ['', ''],
        ['Signature: ____________________', 'Signature: ____________________'],
        ['Date: ________________________', 'Date: ________________________'],
    ]

    signature_table = Table(signature_data, colWidths=[87.5 * mm, 87.5 * mm], rowHeights=[10 * mm, 15 * mm, 10 * mm, 10 * mm])

    signature_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))

    story.append(Spacer(1, 5 * mm))
    story.append(signature_table)
    story.append(Spacer(1, 5 * mm))

    story.append( Paragraph ('DRAFT TEMPLATE - SUBJECT TO HOA CLIENT VALIDATION.',normal_style))

    def draw_footer(canvas, doc):

        canvas.saveState()

        canvas.setFont('Helvetica', 8)

        canvas.setFillColor(colors.grey)

        canvas.drawString(18 * mm, 10 * mm, 'HOA Management System - Provisional Document')

        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f'Page {doc.page}')

        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)

    output.seek(0)

    return output.read()


# ==========================================
# FORMS LIBRARY PAGE
# ==========================================

@staff_required
@require_GET
def forms_library(request):

    forms = []

    for slug, definition in FORM_DEFINITIONS.items():

        forms.append({
            'slug': slug,
            **definition,
        })

    return render(
        request,
        'reports/forms_library.html',
        {'forms': forms}
    )


# ==========================================
# DOWNLOAD BLANK FORM
# ==========================================

@staff_required
@require_GET
def blank_form_pdf(request, form_type):

    definition = FORM_DEFINITIONS.get(form_type)

    if not definition:
        return HttpResponseBadRequest('Unknown form type.')

    pdf_content = generate_form_pdf(
        definition['title'],
        definition['sections'],
        definition['description']
    )

    response = HttpResponse(
        pdf_content,
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{form_type}_blank.pdf"'
    )

    return response


# ==========================================
# DOWNLOAD COMPLETED RECORD
# ==========================================

@staff_required
@require_GET
def completed_form_pdf(request, form_type):

    definition = FORM_DEFINITIONS.get(form_type)

    if not definition:
        return HttpResponseBadRequest('Unknown form type.')

    model_key = definition['model_key']

    model = RECORD_MODELS.get(model_key)

    if model is None:
        return HttpResponseBadRequest('Unsupported record type.')

    record_id = request.GET.get('record_id', '').strip()

    if not record_id.isdigit() or int(record_id) <= 0:
        return HttpResponseBadRequest(
            'Please provide a valid record ID.'
        )

    queryset = model.objects.all()

    if model_key == 'assignment':
        queryset = queryset.select_related(
            'member',
            'property'
        )

    elif model_key == 'assessment':
        queryset = queryset.select_related(
            'property',
            'category',
            'created_by',
            'verified_by'
        )

    elif model_key == 'payment':
        queryset = queryset.select_related(
            'payer',
            'property',
            'received_by',
            'voided_by'
        )

    record = get_object_or_404(
        queryset,
        pk=int(record_id)
    )

    sections = get_completed_record_sections(
        model_key,
        record
    )

    pdf_content = generate_form_pdf(
        f"{definition['title']} - Completed Record",
        sections,
        f"Record ID: {record.pk}"
    )

    response = HttpResponse(
        pdf_content,
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{form_type}_{record.pk}.pdf"'
    )

    return response