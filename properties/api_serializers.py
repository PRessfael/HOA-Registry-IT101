from rest_framework import serializers
from .models import Occupant, MembershipAssignment
from members.models import Member

class MembershipAssignmentSerializer(serializers.ModelSerializer):

    member_display = serializers.StringRelatedField(
        source='member',
        read_only=True
    )

    property_display = serializers.SerializerMethodField()

    is_active = serializers.SerializerMethodField()

    class Meta:
        model = MembershipAssignment

        fields = [
            'id',
            'member',
            'member_display',
            'property',
            'property_display',
            'relationship',
            'is_primary_contact',
            'start_date',
            'end_date',
            'notes',
            'is_active',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'end_date',
            'member_display',
            'property_display',
            'is_active',
            'created_at',
        ]

    def get_property_display(self, obj):
        return (
            f"Block {obj.property.block_number}, "
            f"Lot {obj.property.lot_number}"
        )

    def get_is_active(self, obj):
        return obj.end_date is None

    def validate_member(self, value):
        if value.status != 'ACTIVE':
            raise serializers.ValidationError(
                'Cannot assign an inactive member to a property.'
            )

        return value

    def validate(self, attrs):

        member = attrs.get('member')
        property_obj = attrs.get('property')

        if not member or not property_obj:
            return attrs

        # Check for an existing active assignment.
        existing_assignment = MembershipAssignment.objects.filter(
            member=member,
            property=property_obj,
            end_date__isnull=True
        )

        if existing_assignment.exists():
            raise serializers.ValidationError({
                'member': (
                    'This member already has an active assignment '
                    'to this property.'
                )
            })

        # Check whether another primary contact already exists.
        if attrs.get('is_primary_contact', False):

            existing_primary = MembershipAssignment.objects.filter(
                property=property_obj,
                is_primary_contact=True,
                end_date__isnull=True
            )

            if existing_primary.exists():
                raise serializers.ValidationError({
                    'is_primary_contact': (
                        'This property already has an active primary contact.'
                    )
                })

        return attrs

##==================================================##
class EndMembershipAssignmentSerializer(serializers.Serializer):

    end_date = serializers.DateField(required=False)
##==================================================##

##==================================================##
class OccupantSerializer(serializers.ModelSerializer):

    awardee_display = serializers.SerializerMethodField()

    property_display = serializers.SerializerMethodField()

    is_current = serializers.SerializerMethodField()

    class Meta:
        model = Occupant

        fields = [
            'id',
            'assignment',
            'awardee_display',
            'property_display',
            'first_name',
            'middle_name',
            'last_name',
            'suffix',
            'contact_number',
            'relationship_to_awardee',
            'classification',
            'is_actual_occupant',
            'is_family_member',
            'can_pay_dues',
            'start_date',
            'end_date',
            'is_current',
            'remarks',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'awardee_display',
            'property_display',
            'end_date',
            'is_current',
            'created_at',
        ]

    def get_awardee_display(self, obj):

        member = obj.assignment.member

        return ' '.join(
            item
            for item in [
                member.first_name,
                member.middle_name,
                member.last_name,
                member.suffix,
            ]
            if item
        )

    def get_property_display(self, obj):

        property_obj = obj.assignment.property

        return (
            f"Block {property_obj.block_number}, "
            f"Lot {property_obj.lot_number}"
        )

    def get_is_current(self, obj):
        return obj.is_current

    def validate_assignment(self, value):

        if value.end_date is not None:
            raise serializers.ValidationError(
                'Cannot add an occupant to an ended assignment.'
            )

        return value

    def validate(self, attrs):

        if self.instance:

            assignment = attrs.get(
                'assignment',
                self.instance.assignment
            )

            if assignment.pk != self.instance.assignment_id:
                raise serializers.ValidationError({
                    'assignment': (
                        'An occupant cannot be moved to another '
                        'awardee assignment. End the old occupancy '
                        'and create a new occupant record instead.'
                    )
                })

        return attrs

##==================================================##
class EndOccupantSerializer(serializers.Serializer):

    end_date = serializers.DateField(required=False)

##==================================================##
class AwardeeSuccessionRequestSerializer(serializers.Serializer):

    successor_member = serializers.PrimaryKeyRelatedField(
        queryset=Member.objects.filter(status='ACTIVE')
    )

    effective_date = serializers.DateField()

    document_reference = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=150
    )

    notes = serializers.CharField(
        required=False,
        allow_blank=True
    )