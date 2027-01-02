from django import forms
from django.contrib import admin
from .models import (
    Movie,
    MovieUserList,
    UserSettings,
    MovieViewLog,
    MovieErrorReport,
    Format,
    Language,
    Actor,
    Studio,
    Director,
    ContentRating,
)
from cabinet.models import UserCabinet, CabinetShelf
from contenthandler.models import FailedAddMovie
from inventory.models import InventorySession, InventoryScan
from django.utils.translation import gettext as _


# Register your models here.
@admin.register(Format)
class FormatAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Actor)
class ActorAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Studio)
class StudioAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Director)
class DirectorAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(ContentRating)
class ContentRatingAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ("title_clean", "ean", "release_year")
    search_fields = ("title_clean", "ean", "asin")

    autocomplete_fields = [
        "format",
        "content_rating",
        "actors",
        "directors",
        "studios",
        "languages",
    ]


@admin.register(MovieUserList)
class MovieUserListAdmin(admin.ModelAdmin):
    search_fields = ["user__username", "movie__title_clean", "movie__ean"]
    autocomplete_fields = ["user", "movie", "cabinet", "shelf"]


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["user"]


@admin.register(MovieViewLog)
class MovieViewLogAdmin(admin.ModelAdmin):
    autocomplete_fields = ["movie_user_list"]


@admin.register(MovieErrorReport)
class MovieErrorReportAdmin(admin.ModelAdmin):
    list_display = ("movie", "user", "created_at", "checked_at")
    autocomplete_fields = ["movie", "user", "checked_by"]


@admin.register(FailedAddMovie)
class FailedAddMovieAdmin(admin.ModelAdmin):
    list_display = ("ean", "date_added", "is_movie_update", "checked")
    search_fields = ["ean", "movie__title_clean"]
    autocomplete_fields = ["movie"]


admin.site.site_title = _("blucab site admin")
admin.site.site_header = _("blucab administration")


class InventorySessionAdminForm(forms.ModelForm):
    class Meta:
        model = InventorySession
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        user_id = self.instance.user_id if self.instance and self.instance.pk else None

        if user_id is not None:
            self.fields["default_cabinet"].queryset = UserCabinet.objects.filter(
                user_id=user_id
            ).order_by("name")
            self.fields["default_shelf"].queryset = (
                CabinetShelf.objects.filter(cabinet__user_id=user_id)
                .select_related("cabinet")
                .order_by("cabinet__name", "name")
            )
            self.fields["default_shelf"].label_from_instance = (
                lambda obj: f"{obj.cabinet.name} / {obj.name}"
            )
        else:
            self.fields["default_cabinet"].queryset = (
                UserCabinet.objects.select_related("user").order_by(
                    "user__username", "name"
                )
            )
            self.fields["default_cabinet"].label_from_instance = (
                lambda obj: f"{obj.user.username}: {obj.name}"
            )
            self.fields["default_shelf"].queryset = (
                CabinetShelf.objects.select_related("cabinet", "cabinet__user").order_by(
                    "cabinet__user__username", "cabinet__name", "name"
                )
            )
            self.fields["default_shelf"].label_from_instance = (
                lambda obj: f"{obj.cabinet.user.username}: {obj.cabinet.name} / {obj.name}"
            )


@admin.register(InventorySession)
class InventorySessionAdmin(admin.ModelAdmin):
    form = InventorySessionAdminForm
    list_display = ("user", "started_at", "default_cabinet", "default_shelf")
    list_select_related = ("user", "default_cabinet", "default_shelf")
    search_fields = ("user__username",)
    autocomplete_fields = ("user",)


@admin.register(InventoryScan)
class InventoryScanAdmin(admin.ModelAdmin):
    list_display = (
        "ean",
        "movie",
        "session",
        "scan_count",
        "last_scanned_at",
    )
    search_fields = (
        "ean",
        "movie__title_clean",
        "session__user__username",
    )
    autocomplete_fields = ("movie", "session")
