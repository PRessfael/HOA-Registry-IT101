from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


class CustomUserAdmin(UserAdmin):

    list_display = UserAdmin.list_display + ('role',)

    fieldsets = UserAdmin.fieldsets + (('HOA Position', {'fields': ('role',)}),)

    add_fieldsets = UserAdmin.add_fieldsets + (('HOA Position', {'fields': ('role',)}),)


admin.site.register(User, CustomUserAdmin)