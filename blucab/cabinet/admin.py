from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import UserCabinet, CabinetShelf


class CabinetShelfInline(admin.TabularInline):
    model = CabinetShelf
    extra = 1


@admin.register(UserCabinet)
class UserCabinetAdmin(admin.ModelAdmin):
    list_display = ("name", "user")
    list_select_related = ("user",)
    search_fields = ["name", "user__username"]
    autocomplete_fields = ["user"]
    inlines = [CabinetShelfInline]


@admin.register(CabinetShelf)
class CabinetShelfAdmin(admin.ModelAdmin):
    list_display = ("name", "cabinet", "cabinet_user")
    list_select_related = ("cabinet", "cabinet__user")
    search_fields = ["name", "cabinet__name", "cabinet__user__username"]
    autocomplete_fields = ["cabinet"]

    @admin.display(ordering="cabinet__user__username", description=_("User"))
    def cabinet_user(self, obj):
        return obj.cabinet.user
