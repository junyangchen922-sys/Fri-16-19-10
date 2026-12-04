from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/management/", include("moderation.urls")),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/", include("accounts.me_urls")),
    path("api/v1/", include("marketplace.urls")),
    path("api/v1/", include("interactions.urls")),
    path("api/v1/", include("orders.urls")),
    path("api/v1/", include("uploads.urls")),
]

if settings.DEBUG:
    # Development convenience only. A real deployment puts a web server or
    # object storage in front of the media directory, ideally on a separate
    # origin, because user-uploaded bytes served from the application's own
    # origin are a standing risk.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
