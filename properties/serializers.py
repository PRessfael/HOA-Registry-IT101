from rest_framework import serializers
from .models import Property


class PropertySerializer(serializers.ModelSerializer):

    class Meta:
        model = Property
        fields = [
            'id',
            'block_number',
            'lot_number',
            'address',
            'occupancy_status',
            'title_status',
            'title_date',
            'structure_type',
            'year_first_occupied',
            'year_constructed',
            'number_of_families',
            'notes',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
        ]

    def validate_block_number(self, value):
        return value.strip().upper()

    def validate_lot_number(self, value):
        return value.strip().upper()

    def validate(self, attrs):
        block_number = attrs.get(
            'block_number',
            self.instance.block_number if self.instance else ''
        )

        lot_number = attrs.get(
            'lot_number',
            self.instance.lot_number if self.instance else ''
        )

        existing = Property.objects.filter(
            block_number=block_number,
            lot_number=lot_number
        )

        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise serializers.ValidationError({
                'lot_number': 'This block and lot combination already exists.'
            })

        return attrs