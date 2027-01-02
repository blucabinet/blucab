from django.urls import path
from . import views

urlpatterns = [
    path("", views.CabinetManageView.as_view(), name="cabinet_manage"),
    path("add/", views.CabinetCreateView.as_view(), name="cabinet_add"),
    path("rename/", views.CabinetRenameView.as_view(), name="cabinet_rename"),
    path("delete/", views.CabinetDeleteView.as_view(), name="cabinet_delete"),
    path("<int:cabinet_id>/shelf/add/", views.shelf_add, name="shelf_add"),
    path("shelf/<int:shelf_id>/rename/", views.shelf_rename, name="shelf_rename"),
    path("shelf/<int:shelf_id>/delete/", views.shelf_delete, name="shelf_delete"),
]
