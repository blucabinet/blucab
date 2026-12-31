from django import forms
from django.utils.translation import gettext_lazy as _
from .models import UserCabinet, CabinetShelf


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
        name = (self.cleaned_data.get("name") or "").strip()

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
            self.fields["cabinet"].queryset = UserCabinet.objects.filter(
                user=self.user
            ).order_by("name")


class CabinetRenameForm(forms.Form):
    cabinet = forms.ModelChoiceField(
        queryset=UserCabinet.objects.none(),
        label=_("Cabinet to rename"),
        empty_label=_("--- Choose a cabinet ---"),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    new_name = forms.CharField(
        max_length=100,
        label=_("New cabinet name"),
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": _("e.g. Living Room Cabinet"),
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        if self.user:
            self.fields["cabinet"].queryset = UserCabinet.objects.filter(
                user=self.user
            ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()
        cabinet = cleaned_data.get("cabinet")
        new_name = (cleaned_data.get("new_name") or "").strip()

        if cabinet and new_name:
            cleaned_data["new_name"] = new_name
            if (
                UserCabinet.objects.filter(user=self.user, name=new_name)
                .exclude(pk=cabinet.pk)
                .exists()
            ):
                self.add_error(
                    "new_name",
                    _("You already have a cabinet with this name."),
                )

        return cleaned_data


class ShelfAddForm(forms.ModelForm):
    class Meta:
        model = CabinetShelf
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Shelf 1"),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        self.cabinet = kwargs.pop("cabinet", None)
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()

        if not name:
            raise forms.ValidationError(_("Please enter a shelf name."))

        if (
            self.cabinet
            and CabinetShelf.objects.filter(cabinet=self.cabinet, name=name).exists()
        ):
            raise forms.ValidationError(
                _("This cabinet already has a shelf with this name.")
            )

        return name


class ShelfRenameForm(forms.Form):
    name = forms.CharField(
        max_length=100,
        label=_("New shelf name"),
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": _("e.g. Shelf 1"),
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        self.shelf = kwargs.pop("shelf", None)
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()

        if not name:
            raise forms.ValidationError(_("Please enter a shelf name."))

        if (
            self.shelf
            and CabinetShelf.objects.filter(cabinet=self.shelf.cabinet, name=name)
            .exclude(pk=self.shelf.pk)
            .exists()
        ):
            raise forms.ValidationError(
                _("This cabinet already has a shelf with this name.")
            )

        return name
