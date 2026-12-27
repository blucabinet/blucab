import re
from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.translation import gettext_lazy as _
from dal import autocomplete
from .models import (
    UserCabinet,
    UserSettings,
    MovieUserList,
    Movie,
    MovieErrorReport,
    MovieViewLog,
)

SAFE_EAN_PATTERN = re.compile(r"^[A-Za-z0-9]{1,14}$")


class UpdateUserSettings(forms.ModelForm):
    class Meta:
        model = UserSettings
        fields = [
            "view_is_public",
            "show_view_title",
            "show_view_icon_rented",
            "show_view_icon_new",
            "show_view_button_share",
            "show_view_button_details",
            "show_view_details",
            "show_view_count_disc",
            "default_sort",
            "show_view_count_movie",
            "days_for_new",
            "price_unit",
        ]
        exclude = ["user"]


class UpdateMovie(forms.ModelForm):
    class Meta:
        model = Movie
        fields = [
            "activated",
            "ean",
            "asin",
            "title",
            "title_clean",
            "format",
            "release_year",
            "runtime",
            "content",
            "content_rating",
            "actors",
            "directors",
            "studios",
            "genre",
            "languages",
            "disc_count",
            "movie_count",
            "season_count",
            "episode_count",
            "is_series",
            "is_bluray_uhd",
            "is_bluray_3d",
            "picture_available",
            "picture_url_original",
            "picture_url_original_hd",
            "picture_processed",
            "force_picture_disable",
            "needs_parsing",
            "force_parsing",
            "imdb_id",
            "flickrack_id",
            "date_added",
            "date_updated",
        ]
        widgets = {
            "date_added": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "date_updated": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "picture_url_original": forms.TextInput(attrs={"type": "url"}),
            "picture_url_original_hd": forms.TextInput(attrs={"type": "url"}),
            "content": forms.Textarea(attrs={"rows": 5}),
            "languages": autocomplete.ModelSelect2Multiple(
                url="language-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Languages..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "directors": autocomplete.ModelSelect2Multiple(
                url="director-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Directors..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "actors": autocomplete.ModelSelect2Multiple(
                url="actor-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Actors..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "studios": autocomplete.ModelSelect2Multiple(
                url="studio-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Studios..."),
                    "data-theme": "bootstrap-5",
                },
            ),
        }

    def clean_ean(self):
        ean = (self.cleaned_data.get("ean") or "").strip()
        if not SAFE_EAN_PATTERN.fullmatch(ean):
            raise forms.ValidationError(
                _("EAN/GTIN may only contain letters and digits (max. 14 characters).")
            )
        return ean

class UpdateMovieAsModerator(forms.ModelForm):
    class Meta:
        model = Movie
        fields = [
            "ean",
            "asin",
            "title_clean",
            "format",
            "release_year",
            "runtime",
            "content",
            "content_rating",
            "actors",
            "directors",
            "studios",
            "genre",
            "languages",
            "disc_count",
            "movie_count",
            "season_count",
            "episode_count",
            "is_series",
            "is_bluray_uhd",
            "is_bluray_3d",
            "force_picture_disable",
            "imdb_id",
            "date_updated",
        ]
        widgets = {
            "date_added": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "date_updated": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "content": forms.Textarea(attrs={"rows": 5}),
            "languages": autocomplete.ModelSelect2Multiple(
                url="language-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Languages..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "directors": autocomplete.ModelSelect2Multiple(
                url="director-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Directors..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "actors": autocomplete.ModelSelect2Multiple(
                url="actor-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Actors..."),
                    "data-theme": "bootstrap-5",
                },
            ),
            "studios": autocomplete.ModelSelect2Multiple(
                url="studio-autocomplete",
                attrs={
                    "data-placeholder": _("Choose Studios..."),
                    "data-theme": "bootstrap-5",
                },
            ),
        }

    def clean_ean(self):
        ean = (self.cleaned_data.get("ean") or "").strip()
        if not SAFE_EAN_PATTERN.fullmatch(ean):
            raise forms.ValidationError(
                _("EAN/GTIN may only contain letters and digits (max. 14 characters).")
            )
        return ean


class UpdateMovieUserList(forms.ModelForm):
    class Meta:
        model = MovieUserList
        fields = [
            "activated",
            "inventory_code",
            "archived",
            "rating",
            "viewed",
            "rented",
            "rented_to",
            "rented_since",
            "date_added",
            "price",
            "url_custom",
            "url_name",
            "cabinet",
        ]
        exclude = [
            "user",
            "movie",
        ]
        widgets = {
            "rating": forms.NumberInput(
                attrs={"type": "range", "min": "0", "max": "6", "step": "1"}
            ),
            "rented_since": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "date_added": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "price": forms.NumberInput(attrs={"type": "number", "step": "0.01"}),
            "url_custom": forms.TextInput(attrs={"type": "url"}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        if user:
            self.fields["cabinet"].queryset = UserCabinet.objects.filter(user=user)

    def clean_inventory_code(self):
        inventory_code = self.cleaned_data["inventory_code"]

        if not inventory_code:
            return None

        if (
            MovieUserList.objects.filter(
                user=self.instance.user,
                inventory_code=inventory_code,
            )
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(_("This inventory code is already in use."))

        return inventory_code

    def clean_url_custom(self):
        url_custom = (self.cleaned_data.get("url_custom") or "").strip()
        if not url_custom:
            return ""

        validator = URLValidator(schemes=["http", "https"])
        try:
            validator(url_custom)
        except ValidationError:
            raise forms.ValidationError(
                _("Enter a valid URL starting with http:// or https://.")
            )

        return url_custom


class CabinetAddForm(forms.ModelForm):
    class Meta:
        model = UserCabinet
        fields = ["name"]

        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Living Room Cabinet"),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data.get("name")

        if UserCabinet.objects.filter(user=self.user, name=name).exists():
            raise forms.ValidationError(_("You already have a cabinet with this name."))

        return name


class CabinetDeleteForm(forms.Form):
    cabinet = forms.ModelChoiceField(
        queryset=UserCabinet.objects.none(),
        label=_("Cabinet to delete"),
        empty_label=_("--- Choose a cabinet ---"),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        if self.user:
            self.fields["cabinet"].queryset = UserCabinet.objects.filter(user=self.user)


class AddMovieForm(forms.Form):
    query = forms.CharField(
        max_length=128,
        label=_("EAN/GTIN or Title"),
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": _("Enter EAN/GTIN or search term"),
            }
        ),
    )


class MovieErrorReportForm(forms.ModelForm):
    class Meta:
        model = MovieErrorReport
        fields = ["picture_wrong", "content_wrong", "wrong_ean_asin", "comment"]
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 3}),
        }


class MovieViewLogForm(forms.ModelForm):
    view_date = forms.DateTimeField(
        label=_("Date"),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    season = forms.IntegerField(
        label=_("Season"),
        required=False,
        min_value=0,
        max_value=9999,
    )

    episode = forms.IntegerField(
        label=_("Episode"),
        required=False,
        min_value=0,
        max_value=9999,
    )

    class Meta:
        model = MovieViewLog
        fields = [
            "view_date",
            "season",
            "episode",
            "watched_with",
            "comment",
        ]
