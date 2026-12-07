from django.contrib import admin
from .models import Receipt


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):

    list_display = (
        'receipt_number',
        'payer_name',
        'property_description',
        'amount',
        'issue_date',
        'status',
    )

    search_fields = (
        'receipt_number',
        'payer_name',
        'property_description',
        'reference_number',
    )

    list_filter = (
        'status',
        'issue_date',
    )

    readonly_fields = tuple(
        field.name for field in Receipt._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
