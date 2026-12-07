from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from .models import Payment, PaymentAllocation
from .policies import validate_cash_payment
from .transaction_services import record_cash_payment

from assessments.models import Assessment
from members.models import Member
from properties.models import Occupant

from receipts.models import Receipt


class PaymentSerializer(serializers.ModelSerializer):

    assessment = serializers.PrimaryKeyRelatedField(
        queryset=Assessment.objects.filter(status='VERIFIED'),
        write_only=True,
    )

    payer = serializers.PrimaryKeyRelatedField(
        queryset=Member.objects.filter(status='ACTIVE'),
    )

    paid_by_occupant = serializers.PrimaryKeyRelatedField(
        queryset=Occupant.objects.filter(end_date__isnull=True),
        required=False,
        allow_null=True,
    )

    # Explicitly accept CASH only.
    # A submitted value such as GCASH will fail validation.
    payment_method = serializers.ChoiceField(
        choices=[('CASH', 'Cash')],
        required=False,
        default='CASH',
    )

    payer_display = serializers.StringRelatedField(
        source='payer',
        read_only=True,
    )

    property = serializers.PrimaryKeyRelatedField(
        read_only=True,
    )

    paid_by_name = serializers.CharField(
        read_only=True,
    )

    paid_by_relationship = serializers.CharField(
        read_only=True,
    )

    received_by = serializers.PrimaryKeyRelatedField(
        read_only=True,
    )

    received_by_display = serializers.StringRelatedField(
        source='received_by',
        read_only=True,
    )

    allocations = serializers.SerializerMethodField()

    receipt_number = serializers.SerializerMethodField()

    class Meta:
        model = Payment

        fields = [
            'id',
            'property',
            'payer',
            'payer_display',
            'assessment',
            'paid_by_occupant',
            'paid_by_name',
            'paid_by_relationship',
            'amount',
            'payment_date',
            'payment_method',
            'reference_number',
            'notes',
            'status',
            'received_by',
            'received_by_display',
            'allocations',
            'receipt_number',
            'voided_by',
            'voided_at',
            'void_reason',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'property',
            'paid_by_name',
            'paid_by_relationship',
            'status',
            'received_by',
            'allocations',
            'receipt_number',
            'voided_by',
            'voided_at',
            'void_reason',
            'created_at',
        ]

    def get_allocations(self, obj):

        allocations = PaymentAllocation.objects.filter(
            payment=obj
        ).select_related('assessment')

        return [
            {
                'assessment_id': item.assessment_id,
                'assessment_description': item.assessment.description,
                'amount': str(item.amount),
            }
            for item in allocations
        ]

    def get_receipt_number(self, obj):

        return Receipt.objects.filter(
            payment=obj
        ).values_list(
            'receipt_number',
            flat=True,
        ).first()

    def validate(self, attrs):

        assessment = attrs.get('assessment')
        payer = attrs.get('payer')
        amount = attrs.get('amount')
        occupant = attrs.get('paid_by_occupant')

        if not assessment or not payer or amount is None:
            return attrs

        try:
            validate_cash_payment(
                payer=payer,
                assessment=assessment,
                amount=amount,
                paid_by_occupant=occupant,
            )

        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)

        return attrs

    def create(self, validated_data):

        assessment = validated_data.pop('assessment')

        occupant = validated_data.pop(
            'paid_by_occupant',
            None,
        )

        # The transaction service always records CASH.
        validated_data.pop('payment_method', None)

        request = self.context['request']

        try:
            return record_cash_payment(
                payer=validated_data['payer'],
                assessment=assessment,
                amount=validated_data['amount'],
                payment_date=validated_data['payment_date'],
                received_by=request.user,
                paid_by_occupant=occupant,
                reference_number=validated_data.get(
                    'reference_number',
                    '',
                ),
                notes=validated_data.get(
                    'notes',
                    '',
                ),
            )

        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)