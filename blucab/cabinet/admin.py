from django.contrib import admin
from .models import UserCabinet


@admin.register(UserCabinet)
class UserCabinetAdmin(admin.ModelAdmin):
    search_fields = ["name", "user__username"]
    autocomplete_fields = ["user"]
