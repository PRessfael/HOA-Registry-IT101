from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q, Prefetch

from .models import Member
from .forms import MemberForm

from properties.models import MembershipAssignment


# View all members
@login_required
def member_list(request):

    if not request.user.is_staff:
        raise PermissionDenied

    query = request.GET.get('q', '').strip()

    # Retrieve members and their active property assignments
    members = Member.objects.prefetch_related(

        Prefetch(
            'property_assignments',

            queryset=MembershipAssignment.objects.filter(
                end_date__isnull=True
            ).select_related('property'),

            to_attr='active_property_assignments'
        )

    )

    # Search functionality
    if query:

        members = members.filter(

            Q(first_name__icontains=query) |
            Q(middle_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(contact_number__icontains=query) |
            Q(email__icontains=query)

        )

    # Pagination
    paginator = Paginator(members, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'members': page_obj,
        'page_obj': page_obj,
        'query': query,

        'total_members': Member.objects.count(),

        'matching_members': paginator.count,
    }

    return render(
        request,
        'members/member_list.html',
        context
    )


# Add a new member
@login_required
def member_create(request):

    if not request.user.is_staff:
        raise PermissionDenied

    if request.method == 'POST':

        form = MemberForm(request.POST)

        if form.is_valid():

            member = form.save()

            messages.success(
                request,
                f'{member.first_name} {member.last_name} added successfully.'
            )

            return redirect('members:list')

    else:

        form = MemberForm()

    context = {
        'form': form,
        'page_title': 'Add New Member',
        'button_text': 'Save Member',
    }

    return render(request,'members/member_form.html',context)


# View individual member profile
@login_required
def member_detail(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    member = get_object_or_404(Member,pk=pk)

    active_assignments = member.property_assignments.filter(end_date__isnull=True).select_related('property')

    past_assignments = member.property_assignments.filter(end_date__isnull=False).select_related('property')

    context = {
        'member': member,
        'active_assignments': active_assignments,
        'past_assignments': past_assignments,
    }

    return render(request,'members/member_detail.html',context)


# Edit an existing member
@login_required
def member_update(request, pk):

    if not request.user.is_staff:
        raise PermissionDenied

    member = get_object_or_404(Member,pk=pk)

    if request.method == 'POST':

        form = MemberForm(request.POST,instance=member)

        if form.is_valid():

            member = form.save()

            messages.success(request,
                f'{member.first_name} {member.last_name} updated successfully.'
            )

            return redirect('members:list')

    else:
        form = MemberForm(instance=member)

    context = {
        'form': form,
        'member': member,
        'page_title': 'Edit Member',
        'button_text': 'Update Member',
    }

    return render(request,'members/member_form.html',context)