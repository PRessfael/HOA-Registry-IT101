from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q

from .models import Receipt


# View all receipts
@login_required
def receipt_list(request):

    if not request.user.is_staff:
        raise PermissionDenied

    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')

    receipts = Receipt.objects.select_related(
        'payment',
        'issued_by'
    )

    # Search receipts
    if query:

        receipts = receipts.filter(
            Q(receipt_number__icontains=query) |
            Q(payer_name__icontains=query) |
            Q(property_description__icontains=query) |
            Q(reference_number__icontains=query)
        )

    # Filter receipt status
    if status in dict(Receipt.STATUS_CHOICES):

        receipts = receipts.filter(
            status=status
        )

    # Pagination
    paginator = Paginator(receipts, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'receipts': page_obj,
        'page_obj': page_obj,
        'query': query,
        'status': status,
        'total_receipts': Receipt.objects.count(),
        'matching_receipts': paginator.count,
        'receipt_status_choices': Receipt.STATUS_CHOICES,
    }

    return render(
        request,
        'receipts/receipt_list.html',
        context
    )


# View one receipt
@login_required
def receipt_detail(request, receipt_number):

    if not request.user.is_staff:
        raise PermissionDenied

    receipt = get_object_or_404(
        Receipt.objects.select_related(
            'payment',
            'issued_by'
        ),
        receipt_number=receipt_number
    )

    context = {
        'receipt': receipt,
    }

    return render(
        request,
        'receipts/receipt_detail.html',
        context
    )