"""
URL configuration for blucab project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from register import urls as regview_urls
from main import urls as main_urls
from api import urls as api_urls
from contenthandler import urls as contenthandler_urls
from inventory import urls as inventory_urls
from cabinet import urls as cabinet_urls
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("favicon.ico", RedirectView.as_view(url="/static/favicon.ico")),
    path("admin/", admin.site.urls),
    path("api/", include(api_urls)),
    path("i18n/", include("django.conf.urls.i18n")),
    path("", include(main_urls)),
    path("", include(regview_urls)),
    path("", include(contenthandler_urls)),
    path("inventory/", include(inventory_urls)),
    path("cabinet/", include(cabinet_urls)),
    path(
        "", include("django.contrib.auth.urls")
    ),  # Needs to be included after regview_urls
]

handler400 = "main.handler.handler_400"
handler403 = "main.handler.handler_403"
handler404 = "main.handler.handler_404"
handler500 = "main.handler.handler_500"


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
