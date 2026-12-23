"""
URL configuration for pellet_mgmt_proj project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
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
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from pellet_mgmt_app import views


urlpatterns = [
    path(
        "",
        RedirectView.as_view(pattern_name="historique", permanent=False),
        name="home",
    ),
    path(
        "pellet_mgmt_app/",
        RedirectView.as_view(pattern_name="historique", permanent=False),
        name="app_home",
    ),
    path("admin/", admin.site.urls),
    path("pellet_mgmt_app/stock/", views.stock, name="stock"),
    path("pellet_mgmt_app/historique/", views.historique, name="historique"),
    path("pellet_mgmt_app/dashboard/", views.dashboard, name="dashboard"),
]

if settings.DEBUG:
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns