from rest_framework import serializers
from .models import Assessment, AssessmentCategory
from properties.models import Property
from payments.services import (get_assessment_total_paid, get_assessment_balance)
from django.utils import timezone
from decimal import Decimal
from payments.ledger_services import post_assessment_charge
from django.core.exceptions import ValidationError as DjangoValidationError
from .policies import validate_assessment_rules

class AssessmentCategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = AssessmentCategory

        fields = ['id', 'code', 'name', 'description', 'default_amount', 'frequency', 'is_active',]

class AssessmentSerializer(serializers.ModelSerializer):

    property_display = serializers.SerializerMethodField()
    is_late = serializers.SerializerMethodField()

    category_display = serializers.CharField(source='category.name', read_only=True)

    total_paid = serializers.SerializerMethodField()
    balance_due = serializers.SerializerMethodField()

    class Meta:
        model = Assessment

        fields = [
            'id',
            'property',
            'property_display',
            'category',
            'category_display',
            'amount',
            'description',
            'period_start',
            'period_end',
            'due_date',
            'status',
            'created_by',
            'verified_by',
            'verified_at',
            'verification_notes',
            'total_paid',
            'balance_due',
            'is_late',
            'cancelled_by',
            'cancelled_at',
            'cancellation_reason',
            'cancellation_reference',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'amount',
            'status',
            'created_by',
            'verified_by',
            'verified_at',
            'verification_notes',
            'total_paid',
            'balance_due',
            'is_late',
            'cancelled_by',
            'cancelled_at',
            'cancellation_reason',
            'cancellation_reference',
            'created_at',
            'updated_at',
        ]

    def get_property_display(self, obj):
        return (
            f"Block {obj.property.block_number}, "
            f"Lot {obj.property.lot_number}"
        )

    def get_total_paid(self, obj):
        return get_assessment_total_paid(obj)

    def get_balance_due(self, obj):
        return get_assessment_balance(obj)

    def get_is_late(self, obj):

        if obj.status != 'VERIFIED':
            return False

        if obj.due_date >= timezone.localdate():
            return False

        return get_assessment_balance(obj) > 0

    def validate(self, attrs):

        property_obj = attrs.get('property', self.instance.property if self.instance else None)

        category = attrs.get('category', self.instance.category if self.instance else None)

        period_start = attrs.get('period_start', self.instance.period_start if self.instance else None)

        period_end = attrs.get('period_end', self.instance.period_end if self.instance else None)

        if property_obj and category:

            try:

                validate_assessment_rules(
                    property_obj=property_obj,
                    category=category,
                    period_start=period_start,
                    period_end=period_end,
                    instance=self.instance
                )

            except DjangoValidationError as error:

                raise serializers.ValidationError(error.messages)

        return attrs


class AssessmentDecisionSerializer(serializers.Serializer):

    verification_notes = serializers.CharField(required=False, allow_blank=True, max_length=200)


class AssessmentRateChangeSerializer(serializers.Serializer):

    new_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))

    effective_date = serializers.DateField()

    reason = serializers.CharField(max_length=1000)