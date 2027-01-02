from django.db import transaction
from django.db.models import Q, Count, Case, F, Value, When, IntegerField
from django.db.models.expressions import Func
from django.db.models.functions import Upper
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from django.urls import reverse_lazy, reverse
from .models import (
    User,
    UserSettings,
    MovieUserList,
    Movie,
    MovieViewLog,
)
from cabinet.models import UserCabinet, CabinetShelf
from cabinet.utils import natural_name_key
from .forms import AddMovieForm, MovieErrorReportForm, MovieViewLogForm
from .utils import get_safe_next_url
from contenthandler.tasks import task_add_new_movie


from environs import Env

env = Env()
env.read_env()

DEBUG = env.bool("DEBUG", False)
ALLOW_MOVIE_ERROR_REPORT = env.bool("BLUCAB_ALLOW_MOVIE_ERROR_REPORT", True)

MOVIES_PER_CHUNK = 30
MAX_DB_ID = 9223372036854775807


def _parse_positive_int(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if 0 < parsed <= MAX_DB_ID else None


def _parse_positive_int_list(values):
    parsed_ids = []
    for value in values:
        parsed = _parse_positive_int(value)
        if parsed is not None:
            parsed_ids.append(parsed)
    return parsed_ids


class RegexReplace(Func):
    function = "REGEXP_REPLACE"
    arity = 4


def natural_sort_key(expression, max_digits=20):
    """
    Create a PostgreSQL natural-sort key.

    Every numeric sequence is left-padded with zeros to max_digits.
    Non-numeric text remains unchanged.

    Examples:
        A2B30    -> A00000000000000000002B00000000000000030
        A10B2    -> A00000000000000000010B00000000000000002
        AB3CD30  -> AB00000000000000000003CD00000000000000030
    """
    result = Upper(expression)

    for length in range(1, max_digits + 1):
        pattern = rf"(^|[^0-9])([0-9]{{{length}}})([^0-9]|$)"
        replacement = rf"\1{'0' * (max_digits - length)}\2\3"

        result = RegexReplace(
            result,
            Value(pattern),
            Value(replacement),
            Value("g"),
        )

    return result


def render_movie_collection(request, context):
    page_obj = Paginator(
        context["movieuserlist"],
        MOVIES_PER_CHUNK,
    ).get_page(request.GET.get("page", 1))

    context["movieuserlist"] = page_obj.object_list
    context["page_obj"] = page_obj

    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()
    context["return_url"] = (
        f"{request.path}?{query_string}" if query_string else request.path
    )

    is_partial = request.headers.get("x-requested-with") == "XMLHttpRequest"
    context["is_partial"] = is_partial

    if is_partial:
        template = "main/_view_chunk.html"
    else:
        template = "main/view.html"

    return render(request, template, context)


def legal(request):
    return render(request, "legal/legal.html", {})


def privacy(request):
    return render(request, "legal/privacy.html", {})


def cab_uname(request, uname):
    request_user = request.user
    user_id_query = User.objects.filter(username=uname).first()

    if user_id_query is None:
        return render(request, "error/403_user_not_public.html", status=403)

    user = user_id_query.id
    usersettings = UserSettings.objects.filter(user=user).first()
    view_is_public = usersettings.view_is_public

    if not view_is_public:
        return render(request, "error/403_user_not_public.html", status=403)

    movieuserlist = MovieUserList.objects.filter(user=user, activated=True)
    count_total = movieuserlist.count()

    # Apply filters
    filter_dvd = request.GET.get("filter_dvd") == "1"
    filter_bd = request.GET.get("filter_bd") == "1"
    filter_bd_uhd = request.GET.get("filter_bd_uhd") == "1"
    filter_rented = request.GET.get("filter_rented") == "1"

    if filter_dvd or filter_bd:
        formats = []
        if filter_dvd:
            formats.append("DVD")
        if filter_bd:
            formats.append("Blu-Ray")
        movieuserlist = movieuserlist.filter(movie__format__name__in=formats)

    if filter_bd_uhd:
        movieuserlist = movieuserlist.filter(movie__is_bluray_uhd=True)

    if filter_rented:
        movieuserlist = movieuserlist.filter(rented=True)

    search_query = request.GET.get("search", "")
    if search_query:
        movieuserlist = movieuserlist.filter(
            Q(movie__title_clean__icontains=search_query)
        )

    sort_by = request.GET.get("sort", "")

    if sort_by == "":
        # Preselected sorting
        sort_by = "title_asc"

    sort_mapping = {
        "title_asc": "movie__title_clean",
        "title_desc": "-movie__title_clean",
        "date_asc": "date_added",
        "date_desc": "-date_added",
        "runtime_asc": "movie__runtime",
        "runtime_desc": "-movie__runtime",
    }

    if sort_by in sort_mapping:
        movieuserlist = movieuserlist.order_by(sort_mapping[sort_by], "pk")
    else:
        movieuserlist = movieuserlist.order_by("pk")

    # Update counts after filtering
    count_dvd = movieuserlist.filter(movie__format__name="DVD").count()
    count_bd = movieuserlist.filter(movie__format__name="Blu-Ray").count()
    count_bd_uhd = (
        movieuserlist.filter(movie__format__name="Blu-Ray")
        .filter(movie__is_bluray_uhd=True)
        .count()
    )
    count_rented = movieuserlist.filter(rented=True).count()

    if request_user.is_authenticated:
        # Use the authenticated user's settings
        show_view_title = request_user.user_profile.show_view_title
        show_card_body = show_view_title
    else:
        show_view_title = True
        show_card_body = True

    # Query speed optimizations
    movieuserlist = movieuserlist.select_related(
        "movie",
        "movie__format",
        "cabinet",
        "shelf",
    ).prefetch_related(
        "movie__actors",
        "movie__directors",
        "movie__studios",
        "movie__languages",
    )

    return render_movie_collection(
        request,
        {
            "movieuserlist": movieuserlist,
            "usersettings": usersettings,
            "is_user_view": False,
            "allow_movie_error_report": ALLOW_MOVIE_ERROR_REPORT,
            "uname": uname,
            "show_view_title": show_view_title,
            "show_card_body": show_card_body,
            "count_dvd": count_dvd,
            "count_bd": count_bd,
            "count_bd_uhd": count_bd_uhd,
            "count_rented": count_rented,
            "count_total": count_total,
            "search_query": search_query,
            "sort_by": sort_by,
            "filter_dvd": filter_dvd,
            "filter_bd": filter_bd,
            "filter_bd_uhd": filter_bd_uhd,
            "filter_rented": filter_rented,
        },
    )


@login_required
def view(request):
    user = request.user
    usersettings = user.user_profile

    movieuserlist = MovieUserList.objects.filter(user=user, activated=True)
    count_total = movieuserlist.count()

    active_cabinet_ids = (
        movieuserlist.exclude(cabinet__isnull=True)
        .values_list("cabinet_id", flat=True)
        .distinct()
    )
    cabinets = sorted(
        UserCabinet.objects.filter(id__in=active_cabinet_ids),
        key=natural_name_key,
    )

    # Apply filters
    filter_dvd = request.GET.get("filter_dvd") == "1"
    filter_bd = request.GET.get("filter_bd") == "1"
    filter_bd_uhd = request.GET.get("filter_bd_uhd") == "1"
    filter_rented = request.GET.get("filter_rented") == "1"
    filter_viewed = request.GET.get("filter_viewed", "")
    filter_archived = request.GET.get("filter_archived", "")
    filter_is_series = request.GET.get("filter_is_series", "")
    filter_is_3d = request.GET.get("filter_is_3d", "")
    selected_cabinet = request.GET.get("cabinet", "")
    selected_shelf = request.GET.get("shelf", "")
    search_query = request.GET.get("search", "")

    if filter_dvd or filter_bd:
        formats = []
        if filter_dvd:
            formats.append("DVD")
        if filter_bd:
            formats.append("Blu-Ray")
        movieuserlist = movieuserlist.filter(movie__format__name__in=formats)

    if filter_bd_uhd:
        movieuserlist = movieuserlist.filter(movie__is_bluray_uhd=True)

    if filter_rented:
        movieuserlist = movieuserlist.filter(rented=True)

    if filter_viewed == "1":
        movieuserlist = movieuserlist.filter(viewed=True)
    elif filter_viewed == "0":
        movieuserlist = movieuserlist.filter(viewed=False)

    if filter_archived == "1":
        movieuserlist = movieuserlist.filter(archived=True)
    elif filter_archived == "0":
        movieuserlist = movieuserlist.filter(archived=False)

    if filter_is_series == "1":
        movieuserlist = movieuserlist.filter(movie__is_series=True)
    elif filter_is_series == "0":
        movieuserlist = movieuserlist.filter(movie__is_series=False)

    if filter_is_3d == "1":
        movieuserlist = movieuserlist.filter(movie__is_bluray_3d=True)
    elif filter_is_3d == "0":
        movieuserlist = movieuserlist.filter(movie__is_bluray_3d=False)

    shelves = []
    if selected_cabinet:
        if selected_cabinet == "none":
            movieuserlist = movieuserlist.filter(cabinet__isnull=True)
            selected_shelf = ""
        else:
            cabinet_id = _parse_positive_int(selected_cabinet)
            if cabinet_id is not None:
                movieuserlist = movieuserlist.filter(cabinet_id=cabinet_id)
                selected_cabinet = str(cabinet_id)
                shelves = sorted(
                    CabinetShelf.objects.filter(
                        cabinet_id=cabinet_id,
                        cabinet__user=user,
                    ),
                    key=natural_name_key,
                )
                if selected_shelf == "none":
                    movieuserlist = movieuserlist.filter(shelf__isnull=True)
                elif selected_shelf:
                    shelf_id = _parse_positive_int(selected_shelf)
                    valid_shelf_ids = {shelf.id for shelf in shelves}
                    if shelf_id is not None and shelf_id in valid_shelf_ids:
                        movieuserlist = movieuserlist.filter(shelf_id=shelf_id)
                        selected_shelf = str(shelf_id)
                    else:
                        selected_shelf = ""
            else:
                selected_cabinet = ""
                selected_shelf = ""
    else:
        selected_shelf = ""

    if search_query:
        movieuserlist = movieuserlist.filter(
            Q(movie__title_clean__icontains=search_query)
        )

    sort_mapping = {
        "title_asc": "movie__title_clean",
        "title_desc": "-movie__title_clean",
        "rating_asc": "rating",
        "rating_desc": "-rating",
        "date_asc": "date_added",
        "date_desc": "-date_added",
        "runtime_asc": "movie__runtime",
        "runtime_desc": "-movie__runtime",
    }

    sort_by = request.GET.get("sort") or usersettings.default_sort

    if sort_by in sort_mapping:
        movieuserlist = movieuserlist.order_by(sort_mapping[sort_by], "pk")

    elif sort_by in ("inventory_code_asc", "inventory_code_desc"):
        movieuserlist = movieuserlist.annotate(
            inventory_code_natural=natural_sort_key("inventory_code"),
            inventory_code_empty=Case(
                When(
                    Q(inventory_code__isnull=True) | Q(inventory_code=""),
                    then=Value(1),
                ),
                default=Value(0),
                output_field=IntegerField(),
            ),
        )

        if sort_by == "inventory_code_asc":
            movieuserlist = movieuserlist.order_by(
                "inventory_code_empty",
                F("inventory_code_natural").asc(nulls_last=True),
                "inventory_code",
                "pk",
            )
        else:
            movieuserlist = movieuserlist.order_by(
                "inventory_code_empty",
                F("inventory_code_natural").desc(nulls_last=True),
                "-inventory_code",
                "pk",
            )

    else:
        movieuserlist = movieuserlist.order_by("pk")

    # Update counts after filtering
    count_dvd = movieuserlist.filter(movie__format__name="DVD").count()
    count_bd = movieuserlist.filter(movie__format__name="Blu-Ray").count()
    count_bd_uhd = movieuserlist.filter(
        movie__format__name="Blu-Ray", movie__is_bluray_uhd=True
    ).count()
    count_rented = movieuserlist.filter(rented=True).count()

    # Query speed optimizations
    movieuserlist = movieuserlist.select_related(
        "movie",
        "movie__format",
        "cabinet",
        "shelf",
    ).prefetch_related(
        "movie__actors",
        "movie__directors",
        "movie__studios",
        "movie__languages",
    )

    return render_movie_collection(
        request,
        {
            "movieuserlist": movieuserlist,
            "usersettings": usersettings,
            "is_user_view": True,
            "allow_movie_error_report": ALLOW_MOVIE_ERROR_REPORT,
            "show_card_body": True,
            "count_dvd": count_dvd,
            "count_bd": count_bd,
            "count_bd_uhd": count_bd_uhd,
            "count_rented": count_rented,
            "count_total": count_total,
            "search_query": search_query,
            "sort_by": sort_by,
            "filter_dvd": filter_dvd,
            "filter_bd": filter_bd,
            "filter_bd_uhd": filter_bd_uhd,
            "filter_rented": filter_rented,
            "filter_viewed": filter_viewed,
            "filter_archived": filter_archived,
            "filter_is_series": filter_is_series,
            "filter_is_3d": filter_is_3d,
            "cabinets": cabinets,
            "selected_cabinet": selected_cabinet,
            "shelves": shelves,
            "selected_shelf": selected_shelf,
        },
    )


@login_required
def view_list(request):
    user = request.user

    movieuserlist = MovieUserList.objects.filter(user=user)
    cabinets_qs = UserCabinet.objects.filter(user=user)
    cabinets = sorted(cabinets_qs, key=natural_name_key)
    user_shelves = sorted(
        CabinetShelf.objects.filter(cabinet__user=user),
        key=natural_name_key,
    )
    shelves_by_cabinet = {}
    for shelf in user_shelves:
        shelves_by_cabinet.setdefault(str(shelf.cabinet_id), []).append(
            {"id": str(shelf.id), "name": shelf.name}
        )

    if request.method == "POST":
        action = request.POST.get("action")
        selected_ids = _parse_positive_int_list(
            request.POST.getlist("selected_movies")
        )

        if action and selected_ids:
            selected_movies = movieuserlist.filter(id__in=selected_ids)

            if action == "set_activated":
                selected_movies.update(activated=True)

            elif action == "set_rented":
                selected_movies.update(rented=True)

            elif action == "set_archived":
                selected_movies.update(archived=True)

            elif action == "set_viewed":
                selected_movies.update(viewed=True)

            elif action == "set_cabinet":
                cabinet_id = _parse_positive_int(request.POST.get("cabinet_id"))
                if cabinet_id is not None and cabinets_qs.filter(id=cabinet_id).exists():
                    raw_shelf_id = (request.POST.get("shelf_id") or "").strip()
                    if raw_shelf_id:
                        shelf_id = _parse_positive_int(raw_shelf_id)
                        if (
                            shelf_id is not None
                            and CabinetShelf.objects.filter(
                                id=shelf_id,
                                cabinet_id=cabinet_id,
                                cabinet__user=user,
                            ).exists()
                        ):
                            selected_movies.update(
                                cabinet_id=cabinet_id,
                                shelf_id=shelf_id,
                            )
                        else:
                            messages.error(request, "Invalid shelf selection.")
                            return redirect("view_list")
                    else:
                        selected_movies.update(cabinet_id=cabinet_id, shelf=None)
                else:
                    messages.error(request, "Invalid cabinet selection.")
                    return redirect("view_list")

            elif action == "set_shelf":
                shelf_id = _parse_positive_int(request.POST.get("shelf_id"))
                shelf = (
                    CabinetShelf.objects.select_related("cabinet")
                    .filter(id=shelf_id, cabinet__user=user)
                    .first()
                    if shelf_id is not None
                    else None
                )
                if shelf is not None:
                    selected_movies.update(
                        cabinet_id=shelf.cabinet_id,
                        shelf_id=shelf.id,
                    )
                else:
                    messages.error(request, "Invalid shelf selection.")
                    return redirect("view_list")

            elif action == "unset_activated":
                selected_movies.update(activated=False)

            elif action == "unset_rented":
                selected_movies.update(rented=False)

            elif action == "unset_archived":
                selected_movies.update(archived=False)

            elif action == "unset_viewed":
                selected_movies.update(viewed=False)

            elif action == "unset_cabinet":
                selected_movies.update(cabinet=None, shelf=None)

            elif action == "unset_shelf":
                selected_movies.update(shelf=None)

            elif action == "delete":
                deleted_count, _ = selected_movies.delete()
                messages.warning(
                    request,
                    f"Successfully deleted {deleted_count} movies from your collection.",
                )
                return redirect("view_list")

            messages.success(
                request, f"Action successfully executed for {len(selected_ids)} movies."
            )

        return redirect("view_list")

    movieuserlist = movieuserlist.order_by("movie__title_clean")

    movieuserlist = movieuserlist.select_related(
        "movie", "cabinet", "shelf", "movie__format"
    )

    return render(
        request,
        "main/view_list.html",
        {
            "movieuserlist": movieuserlist,
            "cabinets": cabinets,
            "shelves_by_cabinet": shelves_by_cabinet,
        },
    )


def home(request):
    top_movies = (
        Movie.objects.annotate(added_count=Count("movieuserlist"))
        .filter(added_count__gt=0)
        .order_by("-added_count", "-id")[:10]
    )

    context = {
        "top_movies": top_movies,
    }

    if DEBUG:
        context["alert_text"] = _("DEBUG mode is activated! Not for production usage!")
        context["alert_type"] = "alert-danger"
        return render(request, "main/home.html", context)
    else:
        return render(request, "main/home.html", context)


@login_required
def add_movie(request):
    if request.method == "POST" and "confirm_add" in request.POST:
        ean = request.POST.get("ean")
        try:
            movie = Movie.objects.get(ean=ean)
            obj, created = MovieUserList.objects.get_or_create(
                user=request.user, movie=movie
            )

            if created:
                url = str(reverse_lazy("view"))
                edit_url = str(reverse_lazy("user_movie_settings", args=[movie.id]))
                title = movie.title_clean

                msg = _(
                    "Movie '<a href='%(edit_url)s' class='alert-link'>%(title)s</a>' successfully added to your <a href='%(url)s' class='alert-link'>collection</a>"
                ) % {
                    "url": escape(url),
                    "edit_url": escape(f"{edit_url}?next={request.path}"),
                    "title": escape(title),
                }

                messages.success(request, mark_safe(msg))
                return redirect("add_movie")
            else:
                messages.info(request, _("This movie is already in your collection."))
                return redirect("add_movie")

        except Movie.DoesNotExist:
            messages.error(request, _("Error: Movie not found."))
        return redirect("add_movie")

    # Process the initial EAN input
    if request.method == "POST":
        form = AddMovieForm(request.POST)
        if form.is_valid():
            query = form.cleaned_data["query"].strip()

            # Check if it's an exact EAN match first
            movie_by_ean = Movie.objects.filter(ean=query).first()
            if movie_by_ean:
                if MovieUserList.objects.filter(
                    user=request.user, movie=movie_by_ean
                ).exists():
                    edit_url = str(
                        reverse_lazy("user_movie_settings", args=[movie_by_ean.id])
                    )

                    msg = _(
                        "The movie '%(title)s' is already in your collection. <a href='%(edit_url)s' class='alert-link'>Edit</a>"
                    ) % {
                        "title": escape(movie_by_ean.title_clean),
                        "edit_url": escape(f"{edit_url}?next={request.path}"),
                    }

                    messages.warning(request, mark_safe(msg))
                    return redirect("add_movie")
                return render(
                    request,
                    "main/add_movie_confirm.html",
                    {"movie": movie_by_ean, "ean": query},
                )

            # Verify if it's an EAN
            if query.isdigit() and len(query) >= 8 and len(query) <= 14:
                task_add_new_movie.delay(query)
                messages.info(
                    request,
                    _(
                        "EAN not found. The movie is being fetched in the background. Please check back later."
                    ),
                )
                url = reverse("add_movie")
                return redirect(f"{url}?query={query}")

            movies = (
                Movie.objects.filter(
                    Q(title__icontains=query) | Q(title_clean__icontains=query)
                )
                .select_related("format")
                .distinct()
            )

            if movies.exists():
                user_movie_eans = MovieUserList.objects.filter(
                    user=request.user, movie__in=movies
                ).values_list("movie__ean", flat=True)

                return render(
                    request,
                    "main/add_movie_results.html",
                    {
                        "movies": movies,
                        "query": query,
                        "user_movie_eans": user_movie_eans,
                    },
                )
            else:
                messages.warning(request, _("No movies found matching your search."))
                return redirect("add_movie")
    else:
        initial_query = request.GET.get("query", "")
        form = AddMovieForm(initial={"query": initial_query})

    return render(request, "main/add_movie.html", {"form": form})


@login_required
def add_view_log(request, mu_id):
    movie_user_entry = get_object_or_404(
        MovieUserList,
        id=mu_id,
        user=request.user,
    )
    next_url = get_safe_next_url(request, request.GET.get("next"), default="view")

    if request.method == "POST":
        form = MovieViewLogForm(request.POST)

        if form.is_valid():
            view_log = form.save(commit=False)
            view_log.movie_user_list = movie_user_entry
            view_log.save()

            if not movie_user_entry.viewed:
                movie_user_entry.viewed = True
                movie_user_entry.save()

            messages.success(
                request,
                _("Viewing history updated."),
            )
        else:
            error_messages = []

            for field_name, errors in form.errors.items():
                if field_name in form.fields:
                    field_label = form.fields[field_name].label
                else:
                    field_label = _("Form")

                for error in errors:
                    error_messages.append(f"{field_label}: {error}")

            messages.error(
                request,
                " ".join(error_messages),
            )

    return redirect(next_url)


@login_required
def delete_view_log(request, log_id):
    next_url = get_safe_next_url(request, request.GET.get("next"), default="view")

    if request.method == "POST":
        log = get_object_or_404(
            MovieViewLog, id=log_id, movie_user_list__user=request.user
        )
        movie_user_entry = log.movie_user_list
        log.delete()

        if not movie_user_entry.view_logs.exists():
            movie_user_entry.viewed = False
            movie_user_entry.save()

        messages.success(request, _("Viewing log entry deleted."))

    return redirect(next_url)


@login_required
def view_log_list(request):
    user = request.user

    view_logs = MovieViewLog.objects.filter(movie_user_list__user=user)

    if request.method == "POST":
        action = request.POST.get("action")
        selected_ids = _parse_positive_int_list(request.POST.getlist("selected_logs"))

        if action == "delete" and selected_ids:
            logs_to_delete = view_logs.filter(id__in=selected_ids)

            affected_mu_ids = list(
                logs_to_delete.values_list("movie_user_list_id", flat=True).distinct()
            )

            deleted_count, _ = logs_to_delete.delete()

            for mu_id in affected_mu_ids:
                mu = MovieUserList.objects.get(id=mu_id)
                if not mu.view_logs.exists():
                    mu.viewed = False
                    mu.save()

            messages.warning(
                request, f"Successfully deleted {deleted_count} view logs."
            )
        return redirect("view_log_list")

    default_date_from = (
        timezone.localdate(user.date_joined) if user.date_joined else None
    )
    default_date_to = timezone.localdate()

    if "date_from" in request.GET:
        raw_date_from = request.GET.get("date_from", "").strip()
        parsed_date_from = parse_date(raw_date_from) if raw_date_from else None
    else:
        parsed_date_from = default_date_from

    if "date_to" in request.GET:
        raw_date_to = request.GET.get("date_to", "").strip()
        parsed_date_to = parse_date(raw_date_to) if raw_date_to else None
    else:
        parsed_date_to = default_date_to

    if parsed_date_from:
        view_logs = view_logs.filter(view_date__date__gte=parsed_date_from)
        date_from = parsed_date_from.isoformat()
    else:
        date_from = ""

    if parsed_date_to:
        view_logs = view_logs.filter(view_date__date__lte=parsed_date_to)
        date_to = parsed_date_to.isoformat()
    else:
        date_to = ""

    view_logs = view_logs.order_by("-view_date")

    view_logs = view_logs.select_related(
        "movie_user_list",
        "movie_user_list__movie",
    )

    return render(
        request,
        "main/view_log_list.html",
        {
            "view_logs": view_logs,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


@login_required
def report_movie_error(request, movie_id):
    if not ALLOW_MOVIE_ERROR_REPORT:
        return redirect("view")

    movie = get_object_or_404(Movie, id=movie_id)

    if request.method == "POST":
        form = MovieErrorReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.movie = movie
            report.user = request.user
            report.save()

        next_url = get_safe_next_url(request, request.POST.get("next"), default="view")
        return redirect(next_url)
    else:
        form = MovieErrorReportForm()

    next_url = get_safe_next_url(request, request.GET.get("next"), default="")

    return render(
        request,
        "main/report_movie_error.html",
        {
            "form": form,
            "movie": movie,
            "next_url": next_url,
        },
    )
