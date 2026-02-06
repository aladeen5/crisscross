from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('admin/payments/', include('payments.admin_urls')),
    path('', include('website.urls')),
    path('api/', include('payments.api_urls')),
]
