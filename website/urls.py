from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    #path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('register/', views.register_user, name='register'),
    path('record/<int:pk>', views.customer_record, name='record'),
    path('delete_record/<int:pk>', views.delete_record, name='delete_record'),
    path('add_record/', views.add_record, name='add_record'),
    path('update_record/<int:pk>', views.update_record, name='update_record'),

    # Profile & KYC
    path('profile/setup/', views.profile_setup, name='profile_setup'),
    path('kyc/verification/', views.kyc_verification, name='kyc_verification'),

    # Payments
    path('payment/initiate/', views.initiate_payment, name='initiate_payment'),
    path('payment/<uuid:payment_id>/', views.payment_detail, name='payment_detail'),
    path('payment/history/', views.payment_history, name='payment_history'),

    # Testing only - remove in production
    path('payment/<uuid:payment_id>/simulate/', views.simulate_payment_flow, name='simulate_payment'),
]
