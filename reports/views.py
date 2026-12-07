from calendar import monthrange
from datetime import date
from decimal import Decimal
from functools import wraps

from django.http import JsonResponse
from django.utils import timezone
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.db.models import Sum, Q, Value, F, DecimalField, ExpressionWrapper
from django.db.models.functions import Coalesce

from assessments.models import Assessment

from .services import generate_report


# API access restriction
def staff_api_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:

            return JsonResponse({
                'error': 'Authentication required.'
            }, status=401)

        if not request.user.is_staff:

            return JsonResponse({
                'error': 'You are not authorized to access this report.'
            }, status=403)

        return view_func(request, *args, **kwargs)

    return wrapper


# Read and validate integer query parameters
def get_integer_parameter(request, name, default, minimum, maximum):

    raw_value = request.GET.get(name)

    if raw_value is None or raw_value == '':

        return default

    try:

        value = int(raw_value)

    except (TypeError, ValueError):

        raise ValueError(
            f'{name} must be a valid integer.'
        )

    if value < minimum or value > maximum:

        raise ValueError(
            f'{name} must be between {minimum} and {maximum}.'
        )

    return value


# Monthly Report API
@staff_api_required
def monthly_report_api(request):

    current_date = timezone.localdate()

    try:

        year = get_integer_parameter(
            request,
            'year',
            current_date.year,
            2000,
            2100
        )

        month = get_integer_parameter(
            request,
            'month',
            current_date.month,
            1,
            12
        )

    except ValueError as error:

        return JsonResponse({
            'error': str(error)
        }, status=400)

    start_date = date(year, month, 1)

    last_day = monthrange(year, month)[1]

    end_date = date(year, month, last_day)

    data = generate_report(
        start_date,
        end_date
    )

    data['report_type'] = 'MONTHLY'

    return JsonResponse(data)


# Quarterly Report API
@staff_api_required
def quarterly_report_api(request):

    current_date = timezone.localdate()

    current_quarter = (
        (current_date.month - 1) // 3
    ) + 1

    try:

        year = get_integer_parameter(
            request,
            'year',
            current_date.year,
            2000,
            2100
        )

        quarter = get_integer_parameter(
            request,
            'quarter',
            current_quarter,
            1,
            4
        )

    except ValueError as error:

        return JsonResponse({
            'error': str(error)
        }, status=400)

    start_month = (quarter - 1) * 3 + 1

    end_month = start_month + 2

    start_date = date(
        year,
        start_month,
        1
    )

    last_day = monthrange(
        year,
        end_month
    )[1]

    end_date = date(
        year,
        end_month,
        last_day
    )

    data = generate_report(
        start_date,
        end_date
    )

    data['report_type'] = 'QUARTERLY'

    data['period']['quarter'] = quarter

    return JsonResponse(data)


# Outstanding Assessment API
@staff_api_required
def outstanding_balances_api(request):

    query = request.GET.get('q', '').strip()

    decimal_field = DecimalField(
        max_digits=12,
        decimal_places=2
    )

    zero = Value(
        Decimal('0.00'),
        output_field=decimal_field
    )

    # Retrieve verified assessments
    assessments = Assessment.objects.filter(
        status='VERIFIED'
    ).select_related(
        'property',
        'category'
    )

    # Calculate confirmed allocations for each assessment
    assessments = assessments.annotate(

        currently_paid=Coalesce(

            Sum(
                'payment_allocations__amount',
                filter=Q(
                    payment_allocations__payment__status='CONFIRMED'
                )
            ),

            zero,

            output_field=decimal_field
        )

    )

    # Calculate remaining balance
    assessments = assessments.annotate(

        current_balance=ExpressionWrapper(

            F('amount') - F('currently_paid'),

            output_field=decimal_field

        )

    ).filter(
        current_balance__gt=Decimal('0.00')
    )

    # Search
    if query:

        assessments = assessments.filter(

            Q(property__block_number__icontains=query) |
            Q(property__lot_number__icontains=query) |
            Q(category__name__icontains=query) |
            Q(description__icontains=query)

        )

    # Pagination
    paginator = Paginator(assessments, 20)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    # Format results
    results = []

    for assessment in page_obj:

        results.append({

            'assessment_id': assessment.pk,

            'property': {
                'block_number': assessment.property.block_number,
                'lot_number': assessment.property.lot_number,
            },

            'category': assessment.category.name,

            'description': assessment.description,

            'assessment_amount': assessment.amount,

            'currently_paid': assessment.currently_paid,

            'current_balance': assessment.current_balance,

            'due_date': assessment.due_date,

        })

    # Calculate matching outstanding balance
    total_balance = assessments.aggregate(
        total=Sum('current_balance')
    )['total'] or Decimal('0.00')

    return JsonResponse({

        'total_matching_assessments': paginator.count,

        'total_current_outstanding_balance': total_balance,

        'current_page': page_obj.number,

        'total_pages': paginator.num_pages,

        'has_previous': page_obj.has_previous(),

        'has_next': page_obj.has_next(),

        'results': results,

    })