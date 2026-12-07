from rest_framework import viewsets, filters
from rest_framework.authentication import SessionAuthentication

from accounts.permissions import IsStaffUser

from .models import Receipt
from .api_serializers import ReceiptSerializer


class ReceiptViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = Receipt.objects.select_related(
        'payment',
        'issued_by'
    ).all()

    serializer_class = ReceiptSerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'receipt_number',
        'payer_name',
        'property_description',
        'reference_number',
    ]

    ordering_fields = [
        'receipt_number',
        'issue_date',
        'amount',
    ]

    ordering = ['-issue_date']

    lookup_field = 'receipt_number'
    lookup_value_regex = r'[^/]+'

    http_method_names = [
        'get',
        'head',
        'options',
    ]

    def get_queryset(self):

        queryset = super().get_queryset()

        receipt_status = self.request.query_params.get('status')

        if receipt_status:
            queryset = queryset.filter(
                status=receipt_status.upper()
            )

        issue_date = self.request.query_params.get('issue_date')

        if issue_date:
            queryset = queryset.filter(
                issue_date=issue_date
            )

        return queryset