
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response

from accounts.permissions import IsPresident

from .models import FinancialAdjustment
from .adjustment_api_serializers import FinancialAdjustmentSerializer

from .adjustment_services import (
    approve_financial_adjustment,
    reject_financial_adjustment,
    complete_government_refund,
)


class FinancialAdjustmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):

    serializer_class = FinancialAdjustmentSerializer
    permission_classes = [IsPresident]

    queryset = FinancialAdjustment.objects.select_related(
        'property',
        'awardee',
        'category',
        'assessment',
        'payment',
        'requested_by',
        'approved_by',
        'rejected_by',
        'completed_by',
    )

    http_method_names = [
        'get',
        'post',
        'head',
        'options',
    ]

    def _service_error(self, error):
        raise DRFValidationError({
            'detail': error.messages,
        })

    @action(
        detail=True,
        methods=['post'],
    )
    def approve(self, request, pk=None):

        try:
            adjustment = approve_financial_adjustment(
                pk,
                request.user,
            )

        except DjangoValidationError as error:
            self._service_error(error)

        serializer = self.get_serializer(adjustment)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post'],
    )
    def reject(self, request, pk=None):

        reason = request.data.get('reason', '')

        try:
            adjustment = reject_financial_adjustment(
                pk,
                request.user,
                reason,
            )

        except DjangoValidationError as error:
            self._service_error(error)

        serializer = self.get_serializer(adjustment)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post'],
        url_path='complete-refund',
    )
    def complete_refund(self, request, pk=None):

        reference = request.data.get(
            'completion_reference',
            '',
        )

        try:
            adjustment = complete_government_refund(
                pk,
                request.user,
                reference,
            )

        except DjangoValidationError as error:
            self._service_error(error)

        serializer = self.get_serializer(adjustment)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )
