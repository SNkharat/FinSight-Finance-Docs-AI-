from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class FinSightUserAdmin(UserAdmin):
    list_display = ["username", "email", "role", "company", "is_active", "is_superuser"]
    list_filter = ["role", "company", "is_active", "is_superuser"]

    # Add our 2 fields to the user edit page and the "add user" page
    fieldsets = UserAdmin.fieldsets + (("FinSight", {"fields": ("role", "company")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("FinSight", {"fields": ("role", "company")}),)