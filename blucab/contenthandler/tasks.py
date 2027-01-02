import os
from django.conf import settings
from django.http import JsonResponse
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required

from celery import shared_task
from celery.result import AsyncResult

from .content_handler import handler
from .models import FailedAddMovie
from main.models import Movie

User = get_user_model()


@login_required
def check_task_status(request, task_id):
    owned_task_ids = request.session.get("owned_task_ids", [])
    if task_id not in owned_task_ids:
        return JsonResponse({"error": "Forbidden"}, status=403)

    task = AsyncResult(task_id)

    result = task.result
    if isinstance(result, Exception):
        result = None

    return JsonResponse(
        {
            "state": task.state,
            "result": result,
        }
    )


@shared_task(rate_limit="10/m")
def task_add_new_movie(ean: str) -> bool:
    ch = handler()
    success, exists = ch.add_new_movie(ean)

    if success and not exists:
        print(f"Successfully added new movie with EAN {ean}")
        return True

    if not success and exists:
        print(f"Movie with EAN {ean} already exists in database.")
        return False

    if not success and not exists:
        FailedAddMovie.objects.create(ean=ean)
        print(f"Failed to add movie with EAN {ean}. Saving to FailedAddMovie.")
        return False

    return False


@shared_task(rate_limit="30/m")
def task_update_movie(movie_id: int) -> bool:
    try:
        movie = Movie.objects.get(id=movie_id)
    except Movie.DoesNotExist:
        return False

    ch = handler()
    success = ch.update_movie(movie)

    return success


@shared_task(rate_limit="2/m")
def task_content_update() -> None:
    ch = handler()
    ch.content_update()

    return


@shared_task(rate_limit="30/m")
def task_import_csv(filename: str, user_id: int) -> bool:
    # Needs to be user_id because User objects can't be passed to Celery tasks!
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return False

    ch = handler()
    success = ch.csv_importer(filename=filename, user=user)

    if success:
        task_content_update.delay()
        pass

    file_path = os.path.join(settings.BASE_DIR, "import", filename)
    if os.path.exists(file_path):
        os.remove(file_path)

    return success
