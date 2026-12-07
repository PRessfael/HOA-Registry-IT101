from rest_framework import serializers

from .models import Receipt


class ReceiptSerializer(serializers.ModelSerializer):

    payment = serializers.PrimaryKeyRelatedField(
        read_only=True
    )

    issued_by = serializers.PrimaryKeyRelatedField(
        read_only=True,
        allow_null=True
    )

    class Meta:
        model = Receipt

        fields = [
            'id',
            'receipt_number',
            'payment',
            'issue_date',
            'issued_at',
            'payer_name',
            'property_description',
            'amount',
            'payment_date',
            'payment_method',
            'reference_number',
            'received_by_name',
            'issued_by',
            'issued_by_name',
            'status',
            'voided_at',
            'void_reason',
        ]

        read_only_fields = fields