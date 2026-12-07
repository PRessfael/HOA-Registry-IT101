from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.exceptions import ValidationError

from payments.ledger_services import post_assessment_charge
from .models import Assessment
from .forms import AssessmentForm
from payments.services import get_assessment_total_paid,get_assessment_balance


# View all assessments
@login_required
def assessment_list(request):

    if not request.user.is_staff:
        raise PermissionDenied

    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')

    assessments = Assessment.objects.select_related(
        'property',
        'category',
        'created_by',
        'verified_by'
    )

    # Search assessments
    if query:

        assessments = assessments.filter(
            Q(property__block_number__icontains=query) |
            Q(property__lot_number__icontains=query) |
            Q(category__name__icontains=query) |
            Q(description__icontains=query)
        )

    # Filter by verification status
    if status in dict(Assessment.STATUS_CHOICES):

        assessments = assessments.filter(
            status=status
        )

    # Pagination
    paginator = Paginator(assessments, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'assessments': page_obj,
        'page_obj': page_obj,
        'query': query,
        'status': status,
        'total_assessments': Assessment.objects.count(),
        'matching_assessments': paginator.count,
    }

    return render(
        request,
        'assessments/assessment_list.html',
        context
    )


# Create an assessment
@login_required
def assessment_create(request):

    if not request.user.is_staff:
        raise PermissionDenied

    if request.method == 'POST':

        form = AssessmentForm(request.POST)

        if form.is_valid():

            assessment = form.save(commit=False)

            assessment.amount = assessment.category.default_amount
            assessment.created_by = request.user
            assessment.status = 'PENDING'

            assessment.save()

            messages.success(request, 'Assessment created and submitted for verification.')

            return redirect('assessments:detail', pk=assessment.pk)

    else:

        form = AssessmentForm()

    context = {
        'form': form,
        'page_title': 'Create Assessment',
        'button_text': 'Submit for Verification',
    }

    return render(
        request,
        'assessments/assessment_form.html',
        context
    )


# View one assessment
@login_required
def assessment_detail(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    assessment = get_object_or_404(
        Assessment.objects.select_related(
            'property',
            'category',
            'created_by',
            'verified_by'
        ),
        pk=pk
    )

    context = {
        'assessment': assessment,

        'total_paid': get_assessment_total_paid(assessment),

        'balance_due': get_assessment_balance(assessment),
    }

    return render(
        request,
        'assessments/assessment_detail.html',
        context
    )


# Edit a pending or rejected assessment
@login_required
def assessment_update(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    assessment = get_object_or_404(
        Assessment,
        pk=pk
    )

    if assessment.status not in ['PENDING', 'REJECTED']:

        messages.error(
            request,
            'Only pending or rejected assessments can be edited.'
        )

        return redirect(
            'assessments:detail',
            pk=assessment.pk
        )

    if request.method == 'POST':

        form = AssessmentForm(
            request.POST,
            instance=assessment
        )

        if form.is_valid():

            assessment = form.save(commit=False)

            # Resubmit for verification
            assessment.status = 'PENDING'
            assessment.verified_by = None
            assessment.verified_at = None
            assessment.verification_notes = ''

            assessment.save()

            messages.success(
                request,
                'Assessment updated and resubmitted for verification.'
            )

            return redirect(
                'assessments:detail',
                pk=assessment.pk
            )

    else:

        form = AssessmentForm(
            instance=assessment
        )

    context = {
        'form': form,
        'assessment': assessment,
        'page_title': 'Edit Assessment',
        'button_text': 'Resubmit Assessment',
    }

    return render(
        request,
        'assessments/assessment_form.html',
        context
    )


# Verify an assessment

@login_required
@require_POST
def assessment_verify(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    try:
        with transaction.atomic():

            assessment = get_object_or_404(
                Assessment.objects.select_for_update(),
                pk=pk
            )

            if assessment.status != 'PENDING':
                messages.error(
                    request,
                    'Only pending assessments can be verified.'
                )

            else:
                assessment.status = 'VERIFIED'
                assessment.verified_by = request.user
                assessment.verified_at = timezone.now()

                assessment.verification_notes = request.POST.get(
                    'verification_notes',
                    ''
                ).strip()

                assessment.save()

                # Create the assessment debit in the financial ledger.
                post_assessment_charge(
                    assessment,
                    request.user
                )

                messages.success(
                    request,
                    'Assessment verified and posted to the financial ledger.'
                )

    except ValidationError as error:

        messages.error(
            request,
            'Assessment verification failed: '
            + '; '.join(error.messages)
        )

    return redirect(
        'assessments:detail',
        pk=pk
    )


# Reject an assessment
@login_required
@require_POST
def assessment_reject(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    assessment = get_object_or_404(
        Assessment,
        pk=pk
    )

    reason = request.POST.get(
        'verification_notes',
        ''
    ).strip()

    if assessment.status != 'PENDING':

        messages.error(
            request,
            'Only pending assessments can be rejected.'
        )

    elif not reason:

        messages.error(
            request,
            'A rejection reason is required.'
        )

    else:

        assessment.status = 'REJECTED'
        assessment.verified_by = request.user
        assessment.verified_at = timezone.now()
        assessment.verification_notes = reason

        assessment.save()

        messages.warning(
            request,
            'Assessment rejected. The creator can edit and resubmit it.'
        )

    return redirect(
        'assessments:detail',
        pk=assessment.pk
    )


def require_president(request):

    if not (
        request.user.is_authenticated
        and request.user.is_staff
        and request.user.role == 'PRESIDENT'
    ):
        raise PermissionDenied