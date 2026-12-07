from django.contrib import admin
from .models import Property, MembershipAssignment, Occupant


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'block_number',
        'lot_number',
        'occupancy_status',
        'created_at',
    )

    search_fields = (
        'block_number',
        'lot_number',
        'address',
    )

    list_filter = ('occupancy_status',)


@admin.register(MembershipAssignment)
class MembershipAssignmentAdmin(admin.ModelAdmin):

    list_display = (
        'member',
        'property',
        'relationship',
        'is_primary_contact',
        'start_date',
        'end_date',
    )

    search_fields = (
        'member__first_name',
        'member__last_name',
        'property__block_number',
        'property__lot_number',
    )

    list_filter = (
        'relationship',
        'is_primary_contact',
    )

@admin.register(Occupant)
class OccupantAdmin(admin.ModelAdmin):

    list_display = (
        'first_name',
        'last_name',
        'assignment',
        'relationship_to_awardee',
        'is_family_member',
        'can_pay_dues',
        'end_date',
    )

    search_fields = (
        'first_name',
        'last_name',
        'contact_number',
        'assignment__member__first_name',
        'assignment__member__last_name',
        'assignment__property__block_number',
        'assignment__property__lot_number',
    )

    list_filter = (
        'is_family_member',
        'can_pay_dues',
        'is_actual_occupant',
    )