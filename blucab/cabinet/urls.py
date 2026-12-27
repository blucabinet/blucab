from django.urls import path
from . import views

urlpatterns = [
    path("add/", views.CabinetCreateView.as_view(), name="cabinet_add"),
    path("rename/", views.CabinetRenameView.as_view(), name="cabinet_rename"),
    path("delete/", views.CabinetDeleteView.as_view(), name="cabinet_delete"),
]
