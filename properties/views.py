from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import Property, MembershipAssignment
from .forms import PropertyForm, MembershipAssignmentForm


# View all properties
@login_required
def property_list(request):

    if not request.user.is_staff:
        raise PermissionDenied

    query = request.GET.get('q', '').strip()

    status = request.GET.get('status', '')

    properties = Property.objects.all()

    # Search block, lot, or address
    if query:

        properties = properties.filter(
            Q(block_number__icontains=query) |
            Q(lot_number__icontains=query) |
            Q(address__icontains=query)
        )

    # Filter occupancy status
    if status in dict(Property.OCCUPANCY_CHOICES):

        properties = properties.filter(
            occupancy_status=status
        )

    # Pagination
    paginator = Paginator(properties, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'properties': page_obj,
        'page_obj': page_obj,
        'query': query,
        'status': status,
        'total_properties': Property.objects.count(),
        'matching_properties': paginator.count,
    }

    return render(
        request,
        'properties/property_list.html',
        context
    )


# Add a property
@login_required
def property_create(request):

    if not request.user.is_staff:
        raise PermissionDenied

    if request.method == 'POST':

        form = PropertyForm(request.POST)

        if form.is_valid():

            property_obj = form.save()

            messages.success(
                request,
                'Property registered successfully.'
            )

            return redirect(
                'properties:detail',
                pk=property_obj.pk
            )

    else:

        form = PropertyForm()

    context = {
        'form': form,
        'page_title': 'Register Property',
        'button_text': 'Save Property',
    }

    return render(
        request,
        'properties/property_form.html',
        context
    )


# View an individual property
@login_required
def property_detail(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    property_obj = get_object_or_404(
        Property,
        pk=pk
    )

    current_assignments = property_obj.member_assignments.filter(
        end_date__isnull=True
    ).select_related('member')

    past_assignments = property_obj.member_assignments.filter(
        end_date__isnull=False
    ).select_related('member')

    context = {
        'property': property_obj,
        'current_assignments': current_assignments,
        'past_assignments': past_assignments,
    }

    return render(
        request,
        'properties/property_detail.html',
        context
    )


# Edit a property
@login_required
def property_update(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    property_obj = get_object_or_404(
        Property,
        pk=pk
    )

    if request.method == 'POST':

        form = PropertyForm(
            request.POST,
            instance=property_obj
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Property information updated successfully.'
            )

            return redirect(
                'properties:detail',
                pk=property_obj.pk
            )

    else:

        form = PropertyForm(
            instance=property_obj
        )

    context = {
        'form': form,
        'property': property_obj,
        'page_title': 'Edit Property',
        'button_text': 'Update Property',
    }

    return render(
        request,
        'properties/property_form.html',
        context
    )


# Assign a member to a property
@login_required
def assignment_create(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    property_obj = get_object_or_404(
        Property,
        pk=pk
    )

    if request.method == 'POST':

        form = MembershipAssignmentForm(
            request.POST,
            property_obj=property_obj
        )

        if form.is_valid():

            assignment = form.save(commit=False)

            assignment.property = property_obj

            assignment.save()

            messages.success(
                request,
                'Member successfully assigned to property.'
            )

            return redirect(
                'properties:detail',
                pk=property_obj.pk
            )

    else:

        form = MembershipAssignmentForm(
            property_obj=property_obj
        )

    context = {
        'form': form,
        'property': property_obj,
    }

    return render(
        request,
        'properties/assignment_form.html',
        context
    )


# End a member-property assignment
@login_required
@require_POST
def assignment_end(request, assignment_id):

    if not request.user.is_staff:
        raise PermissionDenied

    assignment = get_object_or_404(
        MembershipAssignment,
        pk=assignment_id
    )

    if assignment.end_date is not None:

        messages.warning(
            request,
            'This assignment has already ended.'
        )

    elif timezone.localdate() < assignment.start_date:

        messages.error(
            request,
            'An assignment cannot end before its start date.'
        )

    else:

        assignment.end_date = timezone.localdate()

        assignment.save(update_fields=['end_date'])

        messages.success(
            request,
            'Member-property assignment successfully ended.'
        )

    return redirect(
        'properties:detail',
        pk=assignment.property_id
    )