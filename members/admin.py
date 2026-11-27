from django.contrib import admin
from .models import Member


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'first_name',
        'last_name',
        'contact_number',
        'status',
        'created_at',
    )

    search_fields = (
        'first_name',
        'last_name',
        'contact_number',
        'email',
    )

    list_filter = ('status',)