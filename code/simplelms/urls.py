from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from core import api_docs

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('core.api_urls')),
    path('api/docs/', api_docs.swagger_ui_view, name='api-docs'),
    path('', include('core.urls')),
]

if getattr(settings, 'HAS_SILK', False):
    urlpatterns.append(path('silk/', include('silk.urls', namespace='silk')))

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
