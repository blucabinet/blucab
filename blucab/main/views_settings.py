from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.utils.translation import gettext as _
from .models import UserSettings, MovieUserList, Movie
from cabinet.models import CabinetShelf
from cabinet.utils import natural_name_key
from .forms import (
    UpdateUserSettings,
    UpdateMovieUserList,
    UpdateMovie,
    UpdateMovieAsModerator,
)
from .utils import get_safe_next_url


@login_required
def user_settings(request):
    user = request.user
    user_settings_model = UserSettings.objects.get(user=user)

    if request.method == "POST":
        form = UpdateUserSettings(request.POST, instance=user_settings_model)

        if form.is_valid():
            form.save()
    else:
        form = UpdateUserSettings(instance=user_settings_model)

    return render(
        request,
        "main/settings_user.html",
        {
            "form": form,
            "usersettings": user_settings_model,
        },
    )


@login_required
def movie_settings(request, movie_id):
    user = request.user
    reduced_edit = False

    is_moderator = user.groups.filter(name="Moderator-Movie").exists()
    is_superuser = user.is_superuser

    if not (is_superuser or is_moderator):
        return render(request, "error/403.html", status=403)

    if is_moderator and (not is_superuser):
        reduced_edit = True

    try:
        movie_model = Movie.objects.get(id=movie_id)
    except Movie.DoesNotExist:
        return render(request, "error/404.html", status=404)

    if request.method == "POST":
        if reduced_edit:
            form = UpdateMovieAsModerator(request.POST, instance=movie_model)
        else:
            form = UpdateMovie(request.POST, instance=movie_model)

        if form.is_valid():
            form.save()

        next_url = get_safe_next_url(request, request.POST.get("next"), default="view")
        return redirect(next_url)
    else:
        if reduced_edit:
            form = UpdateMovieAsModerator(instance=movie_model)
        else:
            form = UpdateMovie(instance=movie_model)

    next_url = get_safe_next_url(
        request, request.POST.get("next") or request.GET.get("next"), default=""
    )

    return render(
        request,
        "main/settings_movie.html",
        {"form": form, "movie": movie_model, "next_url": next_url},
    )


@login_required
def user_movie_settings(request, movie_id):
    user = request.user

    try:
        user_movie_model = MovieUserList.objects.get(user=user, movie=movie_id)
    except MovieUserList.DoesNotExist:
        return render(request, "error/404.html", status=404)

    if request.method == "POST" and "delete" in request.POST:
        user_movie_model.delete()
        next_url = get_safe_next_url(request, request.POST.get("next"), default="view")
        return redirect(next_url)

    if request.method == "POST":
        form = UpdateMovieUserList(request.POST, instance=user_movie_model, user=user)

        if form.is_valid():
            form.save()

            next_url = get_safe_next_url(
                request, request.POST.get("next"), default="view"
            )
            return redirect(next_url)
    else:
        form = UpdateMovieUserList(instance=user_movie_model, user=user)

    next_url = get_safe_next_url(
        request, request.POST.get("next") or request.GET.get("next"), default=""
    )

    user_shelves = sorted(
        CabinetShelf.objects.filter(cabinet__user=user),
        key=natural_name_key,
    )
    shelves_by_cabinet = {}
    for shelf in user_shelves:
        shelves_by_cabinet.setdefault(str(shelf.cabinet_id), []).append(
            {"id": str(shelf.id), "name": shelf.name}
        )

    return render(
        request,
        "main/settings_user_movie.html",
        {
            "form": form,
            "movie": user_movie_model.movie,
            "next_url": next_url,
            "shelves_by_cabinet": shelves_by_cabinet,
        },
    )
