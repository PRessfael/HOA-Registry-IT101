
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from receipts.models import Receipt

from .forms import PaymentForm
from .models import Payment
from .transaction_services import record_cash_payment


def require_staff_user(request):

    if not request.user.is_staff:
        raise PermissionDenied


@login_required
def payment_list(request):

    require_staff_user(request)

    query = request.GET.get('q', '').strip()
    payment_status = request.GET.get('status', '')

    payments = Payment.objects.select_related(
        'property',
        'payer',
        'received_by',).order_by('-payment_date', '-created_at',)

    if query:
        payments = payments.filter(
            Q(payer__first_name__icontains=query)
            | Q(payer__last_name__icontains=query)
            | Q(paid_by_name__icontains=query)
            | Q(property__block_number__icontains=query)
            | Q(property__lot_number__icontains=query)
            | Q(reference_number__icontains=query)
        )

    if payment_status in dict(Payment.STATUS_CHOICES):
        payments = payments.filter(
            status=payment_status
        )

    paginator = Paginator(payments, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'payments/payment_list.html',
        {
            'payments': page_obj,
            'page_obj': page_obj,
            'query': query,
            'status': payment_status,
            'total_payments': Payment.objects.count(),
            'matching_payments': paginator.count,
            'payment_status_choices': Payment.STATUS_CHOICES,
        },
    )



@login_required
def payment_create(request):

    if not request.user.is_staff:
        raise PermissionDenied

    form = PaymentForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():

        try:
            payment = record_cash_payment(
                payer=form.cleaned_data['payer'],
                assessment=form.cleaned_data['assessment'],
                amount=form.cleaned_data['amount'],
                payment_date=form.cleaned_data['payment_date'],
                received_by=request.user,
                paid_by_occupant=form.cleaned_data.get(
                    'paid_by_occupant'
                ),
                reference_number=form.cleaned_data.get(
                    'reference_number',
                    ''
                ),
                notes=form.cleaned_data.get(
                    'notes',
                    ''
                )
            )

        except ValidationError as error:

            form.add_error(None, error)

        else:

            messages.success(
                request,
                'Cash payment recorded and internal HOA receipt generated successfully.'
            )

            return redirect(
                'payments:detail',
                pk=payment.pk
            )

    return render(
        request,
        'payments/payment_form.html',
        {
            'form': form,
            'page_title': 'Record Cash Payment',
            'button_text': 'Record Full Cash Payment',
        }
    )


@login_required
def payment_detail(request, pk):

    require_staff_user(request)

    payment = get_object_or_404(
        Payment.objects.select_related(
            'property',
            'payer',
            'received_by',
            'voided_by',
            'paid_by_occupant',
        ).prefetch_related(
            'allocations__assessment__category'
        ),
        pk=pk,
    )

    return render(
        request,
        'payments/payment_detail.html',
        {
            'payment': payment,
            'allocations': payment.allocations.all(),
            'receipt': Receipt.objects.filter(
                payment=payment
            ).first(),
        },
    )
