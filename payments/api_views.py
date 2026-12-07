from django.db import transaction
from django.utils import timezone

from rest_framework import (viewsets, mixins, filters, status)

from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsStaffUser

from .models import Payment
from .api_serializers import PaymentSerializer

from receipts.models import Receipt


class PaymentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet
):

    queryset = Payment.objects.select_related(
        'property',
        'payer',
        'received_by',
        'voided_by'
    )

    serializer_class = PaymentSerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'payer__first_name',
        'payer__last_name',
        'property__block_number',
        'property__lot_number',
        'reference_number',
    ]

    ordering_fields = [
        'amount',
        'payment_date',
        'created_at',
    ]

    ordering = ['-payment_date']

    http_method_names = [
        'get',
        'post',
        'head',
        'options',
    ]

    def get_queryset(self):

        queryset = super().get_queryset()

        payment_status = self.request.query_params.get('status')

        if payment_status:
            queryset = queryset.filter(status=payment_status.upper())
            
        property_id = self.request.query_params.get('property')

        if property_id:
            queryset = queryset.filter(property_id=property_id)

        payer_id = self.request.query_params.get('payer')

        if payer_id:
            queryset = queryset.filter(payer_id=payer_id)

        return queryset