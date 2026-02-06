from django.urls import path
from . import admin_views

urlpatterns = [
    path('dashboard/', admin_views.admin_dashboard, name='admin_dashboard'),
    path('fraud-monitoring/', admin_views.fraud_monitoring, name='fraud_monitoring'),
]