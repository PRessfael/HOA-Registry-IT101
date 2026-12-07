from django.urls import path
from . import views
from . import export_views
from . import additional_export_views
from . import forms_views
from . import verification_views


app_name = 'reports'


urlpatterns = [

    # Monthly financial report
    path(
        'api/monthly/',
        views.monthly_report_api,
        name='monthly'
    ),

    # Quarterly financial report
    path(
        'api/quarterly/',
        views.quarterly_report_api,
        name='quarterly'
    ),

    # Outstanding assessment balances
    path(
        'api/outstanding-balances/',
        views.outstanding_balances_api,
        name='outstanding_balances'
    ),

    path(
    'exports/member-lot-payments/print/',
    export_views.member_lot_payment_print,
    name='member_lot_payment_print'
),

    path(
        'exports/member-lot-payments/pdf/',
        export_views.member_lot_payment_pdf,
     name='member_lot_payment_pdf'
    ),

    path(
        'exports/member-lot-payments/excel/',
        export_views.member_lot_payment_excel,
        name='member_lot_payment_excel'
    ),

    path(
        'exports/<slug:report_type>/print/',
        additional_export_views.additional_report_print,
        name='additional_report_print'
    ),

    path(
        'exports/<slug:report_type>/pdf/',
        additional_export_views.additional_report_pdf,
        name='additional_report_pdf'
    ),

    path(
        'exports/<slug:report_type>/excel/',
        additional_export_views.additional_report_excel,
        name='additional_report_excel'
    ),

    path(
        'forms/',
         forms_views.forms_library,
        name='forms_library'
    ),

    path(
        'forms/<slug:form_type>/blank.pdf',
        forms_views.blank_form_pdf,
        name='blank_form_pdf'
    ),

    path(
        'forms/<slug:form_type>/completed.pdf',
        forms_views.completed_form_pdf,
        name='completed_form_pdf'
    ),

    path(
        'api/financial-ledger/verify/',
        verification_views.verify_financial_ledger_report,
        name='verify_financial_ledger_report'
    ),

    path(
        'api/financial-ledger/verifications/',
        verification_views.financial_ledger_verification_list,
        name='financial_ledger_verification_list',
    ),

    path(
        'api/financial-ledger/verifications/<int:pk>/',
        verification_views.financial_ledger_verification_detail,
        name='financial_ledger_verification_detail',
    ),

]