from django.db import transaction
from django.utils import timezone

from rest_framework import viewsets, filters, mixins
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status

from .serializers import PropertySerializer
from .api_serializers import (MembershipAssignmentSerializer, EndMembershipAssignmentSerializer, OccupantSerializer, EndOccupantSerializer,)
from .models import Property, MembershipAssignment, Occupant
from accounts.permissions import IsPresident, IsStaffUser
from .services import record_awardee_succession
from .api_serializers import AwardeeSuccessionRequestSerializer


class MembershipAssignmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet):

    queryset = MembershipAssignment.objects.select_related(
        'member',
        'property'
    )

    serializer_class = MembershipAssignmentSerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'member__first_name',
        'member__last_name',
        'property__block_number',
        'property__lot_number',
    ]

    ordering_fields = [
        'start_date',
        'created_at',
        'relationship',
    ]

    ordering = ['-start_date']

    http_method_names = [
        'get',
        'post',
        'head',
        'options',
    ]

    def get_queryset(self):

        queryset = super().get_queryset()

        active = self.request.query_params.get('active')

        if active == 'true':
            queryset = queryset.filter(end_date__isnull=True)

        elif active == 'false':
            queryset = queryset.filter(end_date__isnull=False)

        return queryset

        @action(
        detail=True,
        methods=['post'],
        url_path='succession',
        permission_classes=[IsPresident]
    )
        def succession(self, request, pk=None):

            previous_assignment = self.get_object()

            serializer = AwardeeSuccessionRequestSerializer(
                data=request.data
            )

            serializer.is_valid(raise_exception=True)

        try:

            succession = record_awardee_succession(
                previous_assignment_id=previous_assignment.pk,
                successor_member=serializer.validated_data['successor_member'],
                effective_date=serializer.validated_data['effective_date'],
                recorded_by=request.user,
                document_reference=serializer.validated_data.get('document_reference', ''),
                notes=serializer.validated_data.get('notes', '')
            )

        except Exception as error:

            if hasattr(error, 'messages'):
                raise DRFValidationError(error.messages)
            raise

        return Response(
            {
                'message': 'Awardee succession recorded successfully.',
                'succession_id': succession.pk,
                'property_id': succession.property_id,
                'previous_assignment_id': (succession.previous_assignment_id),
                'successor_assignment_id': (succession.successor_assignment_id),
                'effective_date': succession.effective_date,
            },
            status=status.HTTP_201_CREATED
        )

# ==========================================
# PROPERTY API
# ==========================================

class PropertyViewSet(viewsets.ModelViewSet):

    queryset = Property.objects.all()
    serializer_class = PropertySerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'block_number',
        'lot_number',
        'address',
    ]

    ordering_fields = [
        'block_number',
        'lot_number',
        'occupancy_status',
        'created_at',
    ]

    ordering = [
        'block_number',
        'lot_number',
    ]

    http_method_names = [
        'get',
        'post',
        'put',
        'patch',
        'head',
        'options',
    ]

class OccupantViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet
):

    queryset = Occupant.objects.select_related(
        'assignment__member',
        'assignment__property'
    )

    serializer_class = OccupantSerializer

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsStaffUser]

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        'first_name',
        'last_name',
        'contact_number',
        'relationship_to_awardee',
        'assignment__member__first_name',
        'assignment__member__last_name',
        'assignment__property__block_number',
        'assignment__property__lot_number',
    ]

    ordering_fields = [
        'first_name',
        'last_name',
        'start_date',
        'created_at',
    ]

    ordering = ['last_name', 'first_name']

    http_method_names = [
        'get',
        'post',
        'put',
        'patch',
        'head',
        'options',
    ]

    def get_queryset(self):

        queryset = super().get_queryset()

        active = self.request.query_params.get('active')

        if active == 'true':
            queryset = queryset.filter(end_date__isnull=True)

        elif active == 'false':
            queryset = queryset.filter(end_date__isnull=False)

        return queryset

    @action(
        detail=True,
        methods=['post'],
        url_path='end'
    )
    def end_occupancy(self, request, pk=None):

        occupant = self.get_object()

        if occupant.end_date is not None:
            return Response(
                {'error': 'This occupant record has already ended.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = EndOccupantSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        end_date = serializer.validated_data.get(
            'end_date',
            timezone.localdate()
        )

        if end_date < occupant.start_date:
            return Response(
                {
                    'error': (
                        'End date cannot be earlier than start date.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            occupant.end_date = end_date

            occupant.save(
                update_fields=['end_date']
            )

        return Response(
            self.get_serializer(occupant).data,
            status=status.HTTP_200_OK
        )