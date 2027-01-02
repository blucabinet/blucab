from django.urls import path
from . import views

urlpatterns = [
    path("", views.inventory_check, name="inventory_check"),
    path(
        "defaults/",
        views.inventory_update_defaults,
        name="inventory_update_defaults",
    ),
    path(
        "update/<int:entry_id>/",
        views.inventory_update,
        name="inventory_update",
    ),
]
