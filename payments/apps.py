"""
payments/apps.py - App configuration to register signals
"""
from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'payments'
    verbose_name = 'Payment System'

    def ready(self):
        # Import signals to register them
        try:
            import payments.signals
        except ImportError:
            pass