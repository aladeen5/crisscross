"""
payments/api_urls.py - API URL routing
"""
from django.urls import path
from .api_views import (
    api_login,
    PaymentInitiateAPIView,
    PaymentDetailAPIView,
    PaymentListAPIView,
    PaymentStatusAPIView,
    WithdrawalLimitsAPIView,
    UserProfileAPIView,
    FeeEstimateAPIView,
    FraudAlertsAPIView,
    SimulatePaymentFlowAPIView,
    dashboard_summary,
)

app_name = 'payments_api'

urlpatterns = [
    # Dashboard
    path('login/', api_login, name='api-login'),
    path('dashboard/', dashboard_summary, name='dashboard'),

    # Profile
    path('profile/', UserProfileAPIView.as_view(), name='profile'),

    # Payments
    path('payments/', PaymentListAPIView.as_view(), name='payment-list'),
    path('payments/initiate/', PaymentInitiateAPIView.as_view(), name='payment-initiate'),
    path('payments/<uuid:payment_id>/', PaymentDetailAPIView.as_view(), name='payment-detail'),
    path('payments/<uuid:payment_id>/status/', PaymentStatusAPIView.as_view(), name='payment-status'),

    # Fee estimation
    path('payments/estimate-fees/', FeeEstimateAPIView.as_view(), name='estimate-fees'),

    # Withdrawal limits
    path('withdrawals/limits/', WithdrawalLimitsAPIView.as_view(), name='withdrawal-limits'),

    # Fraud alerts (admin only)
    path('fraud-alerts/', FraudAlertsAPIView.as_view(), name='fraud-alerts'),

    # Testing endpoints (remove in production)
    path('payments/<uuid:payment_id>/simulate/', SimulatePaymentFlowAPIView.as_view(), name='simulate-payment'),
]