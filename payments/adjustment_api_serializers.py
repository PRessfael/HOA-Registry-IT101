from rest_framework import serializers

from .models import FinancialAdjustment, Payment

from members.models import Member
from properties.models import Property
from assessments.models import Assessment, AssessmentCategory

from .adjustment_services import create_financial_adjustment

class FinancialAdjustmentSerializer(serializers.ModelSerializer):

    property = serializers.PrimaryKeyRelatedField(
        queryset=Property.objects.all(),
        required=False,
    )

    awardee = serializers.PrimaryKeyRelatedField(
        queryset=Member.objects.all(),
        required=False,
    )

    category = serializers.PrimaryKeyRelatedField(
        queryset=AssessmentCategory.objects.all(),
        required=False,
        allow_null=True,
    )

    assessment = serializers.PrimaryKeyRelatedField(
        queryset=Assessment.objects.all(),
        required=False,
        allow_null=True,
    )

    payment = serializers.PrimaryKeyRelatedField(
        queryset=Payment.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = FinancialAdjustment

        fields = [
            'id',
            'property',
            'awardee',
            'category',
            'assessment',
            'payment',
            'kind',
            'entry_type',
            'amount',
            'effective_date',
            'reason',
            'authority_reference',
            'completion_reference',
            'status',
            'requested_by',
            'approved_by',
            'approved_at',
            'rejected_by',
            'rejected_at',
            'rejection_reason',
            'completed_by',
            'completed_at',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'completion_reference',
            'status',
            'requested_by',
            'approved_by',
            'approved_at',
            'rejected_by',
            'rejected_at',
            'rejection_reason',
            'completed_by',
            'completed_at',
            'created_at',
        ]

    def create(self, validated_data):
        request = self.context['request']

        validated_data['property_obj'] = validated_data.pop('property', None)

        return create_financial_adjustment(
            requested_by=request.user,
            **validated_data,
        )
