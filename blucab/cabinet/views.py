from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, FormView, TemplateView
from main.utils import get_safe_next_url

from .forms import (
    CabinetAddForm,
    CabinetDeleteForm,
    CabinetRenameForm,
    ShelfAddForm,
    ShelfRenameForm,
)
from .models import CabinetShelf, UserCabinet
from .utils import natural_name_key


def _build_manage_redirect_url(request):
    manage_url = reverse("cabinet_manage")
    next_url = get_safe_next_url(
        request,
        request.POST.get("next") or request.GET.get("next"),
        default="",
    )
    if next_url:
        return f"{manage_url}?{urlencode({'next': next_url})}"
    return manage_url


class CabinetViewMixin(LoginRequiredMixin):
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        next_url = get_safe_next_url(
            self.request,
            self.request.GET.get("next") or self.request.POST.get("next"),
            default="",
        )
        if next_url:
            context["next_url"] = next_url
        return context

    def get_success_url(self):
        return get_safe_next_url(
            self.request,
            self.request.POST.get("next"),
            default=reverse_lazy("view"),
        )


class CabinetPreselectMixin:
    def get_initial(self):
        initial = super().get_initial()
        cabinet_id = self.request.GET.get("cabinet")
        if cabinet_id and cabinet_id.isdigit():
            cabinet = UserCabinet.objects.filter(
                pk=int(cabinet_id),
                user=self.request.user,
            ).first()
            if cabinet is not None:
                initial["cabinet"] = cabinet
        return initial


class CabinetManageView(LoginRequiredMixin, TemplateView):
    template_name = "cabinet/cabinet_manage.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cabinets = list(
            UserCabinet.objects.filter(user=self.request.user).prefetch_related(
                "shelves"
            )
        )
        cabinets.sort(key=natural_name_key)
        for cabinet in cabinets:
            cabinet.sorted_shelves = sorted(
                cabinet.shelves.all(), key=natural_name_key
            )

        next_url = get_safe_next_url(
            self.request,
            self.request.GET.get("next"),
            default="",
        )
        manage_url = reverse("cabinet_manage")
        return_to_manage = (
            f"{manage_url}?{urlencode({'next': next_url})}"
            if next_url
            else manage_url
        )

        context["cabinets"] = cabinets
        context["next_url"] = next_url
        context["return_to_manage"] = return_to_manage
        return context


class CabinetCreateView(CabinetViewMixin, CreateView):
    model = UserCabinet
    form_class = CabinetAddForm
    template_name = "cabinet/cabinet_add.html"

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class CabinetRenameView(CabinetPreselectMixin, CabinetViewMixin, FormView):
    form_class = CabinetRenameForm
    template_name = "cabinet/cabinet_rename.html"

    def form_valid(self, form):
        cabinet_to_rename = form.cleaned_data["cabinet"]
        new_name = form.cleaned_data["new_name"]

        if cabinet_to_rename.user == self.request.user:
            cabinet_to_rename.name = new_name
            cabinet_to_rename.save(update_fields=["name"])

        return super().form_valid(form)


class CabinetDeleteView(CabinetPreselectMixin, CabinetViewMixin, FormView):
    form_class = CabinetDeleteForm
    template_name = "cabinet/cabinet_delete.html"

    def form_valid(self, form):
        cabinet_to_delete = form.cleaned_data["cabinet"]

        if cabinet_to_delete.user == self.request.user:
            cabinet_to_delete.delete()

        return super().form_valid(form)


@login_required
@require_POST
def shelf_add(request, cabinet_id):
    cabinet = get_object_or_404(UserCabinet, pk=cabinet_id, user=request.user)
    form = ShelfAddForm(request.POST, cabinet=cabinet)

    if form.is_valid():
        shelf = form.save(commit=False)
        shelf.cabinet = cabinet
        shelf.save()
        messages.success(
            request,
            _("Shelf '%(name)s' added to '%(cabinet)s'.")
            % {"name": shelf.name, "cabinet": cabinet.name},
        )
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)

    return redirect(_build_manage_redirect_url(request))


@login_required
@require_POST
def shelf_rename(request, shelf_id):
    shelf = get_object_or_404(
        CabinetShelf, pk=shelf_id, cabinet__user=request.user
    )
    form = ShelfRenameForm(request.POST, shelf=shelf)

    if form.is_valid():
        shelf.name = form.cleaned_data["name"]
        shelf.save(update_fields=["name"])
        messages.success(
            request,
            _("Shelf renamed to '%(name)s'.") % {"name": shelf.name},
        )
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)

    return redirect(_build_manage_redirect_url(request))


@login_required
@require_POST
def shelf_delete(request, shelf_id):
    shelf = get_object_or_404(
        CabinetShelf, pk=shelf_id, cabinet__user=request.user
    )
    shelf_name = shelf.name
    shelf.delete()
    messages.success(
        request,
        _("Shelf '%(name)s' deleted.") % {"name": shelf_name},
    )
    return redirect(_build_manage_redirect_url(request))
