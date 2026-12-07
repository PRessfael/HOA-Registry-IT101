from django.db import transaction
from django.utils import timezone

from rest_framework import (viewsets, mixins, filters, status)
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Assessment, AssessmentCategory, AssessmentRateHistory
from .api_serializers import AssessmentSerializer, AssessmentCategorySerializer, AssessmentDecisionSerializer, AssessmentRateChangeSerializer
from accounts.permissions import IsStaffUser, IsPresident
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from payments.ledger_services import post_assessment_charge, post_assessment_cancellation



# ==========================================
# ASSESSMENT CATEGORY API
# ==========================================

class AssessmentCategoryViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = AssessmentCategory.objects.filter(is_active = True)

    serializer_class = AssessmentCategorySerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [filters.SearchFilter, filters.OrderingFilter,]

    search_fields = ['code', 'name', 'description',]
    ordering_fields = ['name', 'default_amount',]
    ordering = ['name']

    @action(detail=True, methods=['post'], url_path='change-rate', permission_classes=[IsPresident])
    
    def change_rate(self, request, pk=None):

        serializer = AssessmentRateChangeSerializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        new_amount = serializer.validated_data['new_amount']
        effective_date = serializer.validated_data['effective_date']
        reason = serializer.validated_data['reason'].strip()

        if not reason:
            return Response(
                {'error': 'A reason for the rate change is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

    # For this provisional version, rate changes take effect immediately.
        if effective_date != timezone.localdate():
            return Response(
                {
                    'error': (
                    'Rate changes must use today as their effective date '
                    'until scheduled rate changes are implemented.'
                )
            },
            status=status.HTTP_400_BAD_REQUEST
        )

        with transaction.atomic():

            category = AssessmentCategory.objects.select_for_update().get(pk=pk, is_active=True)

            code = (category.code.strip().lower().replace('_', '-'))

            if code not in ['registration-fee', 'monthly-dues']:

                return Response(
                    {'error': 'This category cannot be changed.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        old_amount = category.default_amount

        if old_amount == new_amount:
            return Response(
                {'error': 'The new rate matches the current rate.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        history = AssessmentRateHistory.objects.create(
            category=category,
            previous_amount=old_amount,
            new_amount=new_amount,
            effective_date=effective_date,
            reason=reason,
            changed_by=request.user
        )

        category.default_amount = new_amount

        category.save(
            update_fields=['default_amount']
        )

        return Response(
        {
            'message': 'Assessment rate updated successfully.',
            'category': category.name,
            'previous_amount': str(old_amount),
            'new_amount': str(new_amount),
            'effective_date': effective_date,
            'history_id': history.pk
        },
        status=status.HTTP_200_OK
    )

    



# ==========================================
# ASSESSMENT API
# ==========================================

class AssessmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    queryset = Assessment.objects.select_related('property', 'category', 'created_by', 'verified_by')

    serializer_class = AssessmentSerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [filters.SearchFilter, filters.OrderingFilter,]

    search_fields = [ 'description', 'property__block_number', 'property__lot_number', 'category__name',]

    ordering_fields = ['amount', 'due_date', 'created_at', 'status',]

    ordering = ['-created_at']

    http_method_names = ['get','post','put', 'patch', 'head', 'options',]

    def get_queryset(self):

        queryset = super().get_queryset()

        assessment_status = self.request.query_params.get('status')

        if assessment_status:
            queryset = queryset.filter(status=assessment_status.upper())

        property_id = self.request.query_params.get('property')

        if property_id:
            queryset = queryset.filter(property_id = property_id)

        return queryset

    def perform_create(self, serializer):

        property_obj = serializer.validated_data['property']

        category = serializer.validated_data['category']

        if property_obj.title_status != 'TITLED':
            raise ValidationError({
                'property': ('Assessments can only be created for titled properties.')
            })

        category_code = category.code.strip().lower().replace('_', '-')

        if category_code not in ['registration-fee', 'monthly-dues',]:
            raise ValidationError({'category': 'This assessment category is not currently allowed.'})

        serializer.save(amount=category.default_amount, created_by=self.request.user, status='PENDING')

    def get_permissions(self):

        if self.action in ['create', 'update', 'partial_update', 'verify', 'reject', 'resubmit', 'cancel',]:
            return [IsPresident()]
        

        return [IsStaffUser()]

    # --------------------------------------
    # UPDATE ASSESSMENT
    # --------------------------------------

    def update(self, request, *args, **kwargs):

        assessment = self.get_object()

        if assessment.status != 'PENDING':
            return Response(
                {
                    'error': (
                        'Only pending assessments can be directly updated. '
                        'Rejected assessments must use the resubmit endpoint.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        return super().update(request, *args, **kwargs)

    # --------------------------------------
    # VERIFY ASSESSMENT
    # --------------------------------------

    @action(detail=True, methods=['post'], url_path='verify')

    def verify(self, request, pk=None):

        current_assessment = self.get_object()
        decision_serializer = AssessmentDecisionSerializer(data=request.data)
        decision_serializer.is_valid(raise_exception=True)
        notes = decision_serializer.validated_data.get('verification_notes', '')

        with transaction.atomic():

            assessment = Assessment.objects.select_for_update().get(pk=current_assessment.pk)

            if assessment.status != 'PENDING':
                return Response({'error': 'Only pending assessments can be verified.'}, status=status.HTTP_400_BAD_REQUEST)

            assessment.status = 'VERIFIED'
            assessment.verified_by = request.user
            assessment.verified_at = timezone.now()
            assessment.verification_notes = notes
            
            assessment.save(update_fields=['status', 'verified_by', 'verified_at', 'verification_notes', 'updated_at',])

            post_assessment_charge(assessment, request.user)

        return Response(self.get_serializer(assessment).data, status = status.HTTP_200_OK)

    # --------------------------------------
    # REJECT ASSESSMENT
    # --------------------------------------

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):

        current_assessment = self.get_object()

        decision_serializer = AssessmentDecisionSerializer(data=request.data)

        decision_serializer.is_valid(raise_exception=True)

        notes = decision_serializer.validated_data.get('verification_notes', '').strip()

        if not notes:
            return Response(
                {
                    'error': 'Please provide a reason for rejection.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            assessment = Assessment.objects.select_for_update().get(pk=current_assessment.pk)

            if assessment.status != 'PENDING':
                return Response(
                    {'error': 'Only pending assessments can be rejected.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            assessment.status = 'REJECTED'
            assessment.verified_by = request.user
            assessment.verified_at = timezone.now()
            assessment.verification_notes = notes

            assessment.save(
                update_fields=[
                    'status',
                    'verified_by',
                    'verified_at',
                    'verification_notes',
                    'updated_at',
                ]
            )

            post_assessment_charge(assessment, request.user)

        return Response(
            self.get_serializer(assessment).data,
            status=status.HTTP_200_OK
        )

    

    # --------------------------------------
    # RESUBMIT REJECTED ASSESSMENT
    # --------------------------------------

    @action(detail=True, methods=['patch'], url_path='resubmit')
    def resubmit(self, request, pk=None):

        current_assessment = self.get_object()

        with transaction.atomic():

            assessment = Assessment.objects.select_for_update().get(
                pk=current_assessment.pk
            )

            if assessment.status != 'REJECTED':
                return Response(
                    {
                        'error': (
                            'Only rejected assessments can be resubmitted.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if not request.data:
                return Response(
                    {
                        'error': 'Provide the corrected assessment information.'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            serializer = self.get_serializer(
                assessment,
                data=request.data,
                partial=True
            )

            serializer.is_valid(raise_exception=True)

            assessment = serializer.save(
                status='PENDING'
            )

        return Response(
            self.get_serializer(assessment).data,
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=['post'], url_path='cancel',permission_classes=[IsPresident])

    def cancel(self, request, pk=None):

        current_assessment = self.get_object()

        reason = request.data.get('reason', '').strip()

        reference = request.data.get('cancellation_reference','').strip()

        if not reason:
            return Response(
                {'error': 'A cancellation reason is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            assessment = Assessment.objects.select_for_update().get(
                pk=current_assessment.pk
            )

        if assessment.status in ['CANCELLED', 'VOID']:
            return Response(
                {'error': 'This assessment is already cancelled or voided.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if assessment.status not in [
            'PENDING',
            'REJECTED',
            'VERIFIED'
        ]:
            return Response(
                {'error': 'This assessment cannot be cancelled.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # A verified assessment has already been posted
        # as a financial debit.
        if assessment.status == 'VERIFIED':

            try:
                post_assessment_cancellation(
                    assessment,
                    request.user,
                    reason
                )

            except DjangoValidationError as error:
                raise ValidationError(error.messages)

        # Pending and rejected assessments have not yet
        # generated a verified assessment charge.
        assessment.status = 'CANCELLED'
        assessment.cancelled_by = request.user
        assessment.cancelled_at = timezone.now()
        assessment.cancellation_reason = reason
        assessment.cancellation_reference = reference

        assessment.save(
            update_fields=[
                'status',
                'cancelled_by',
                'cancelled_at',
                'cancellation_reason',
                'cancellation_reference',
                'updated_at',
            ]
        )

        return Response(
            self.get_serializer(assessment).data,
            status=status.HTTP_200_OK
        )