from django.urls import path
from . import views

urlpatterns = [
    path("add/", views.CabinetCreateView.as_view(), name="cabinet_add"),
    path("delete/", views.CabinetDeleteView.as_view(), name="cabinet_delete"),
]
