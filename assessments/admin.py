from django.contrib import admin

from .models import (Assessment, AssessmentCategory, AssessmentRateHistory,)


@admin.register(AssessmentCategory)
class AssessmentCategoryAdmin(admin.ModelAdmin):

    list_display = ('code', 'name', 'default_amount', 'frequency', 'is_active',)
    search_fields = ('code', 'name',)
    list_filter = ('frequency', 'is_active',)


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'property',
        'category',
        'amount',
        'due_date',
        'status',
        'created_at',
    )

    search_fields = (
        'property__block_number',
        'property__lot_number',
        'category__name',
        'description',
    )

    list_filter = (
        'status',
        'category',
        'due_date',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
        'verified_at',
    )


@admin.register(AssessmentRateHistory)
class AssessmentRateHistoryAdmin(admin.ModelAdmin):

    list_display = (
        'category',
        'previous_amount',
        'new_amount',
        'effective_date',
        'changed_by',
    )

    list_filter = (
        'category',
        'effective_date',
    )

    readonly_fields = tuple(
        field.name
        for field in AssessmentRateHistory._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False