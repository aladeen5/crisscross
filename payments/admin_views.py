"""
payments/admin_views.py - Admin statistics and monitoring views
"""
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from datetime import timedelta
from .models import Payment, FraudAlert, UserProfile, WithdrawalLimit


@staff_member_required
def admin_dashboard(request):
    """Admin dashboard with key metrics"""

    # Time periods
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)

    # Payment Statistics
    total_payments = Payment.objects.count()
    completed_payments = Payment.objects.filter(status='COMPLETED').count()
    failed_payments = Payment.objects.filter(status='FAILED').count()
    pending_payments = Payment.objects.exclude(
        status__in=['COMPLETED', 'FAILED', 'CANCELLED']
    ).count()

    # Revenue calculations
    total_revenue = Payment.objects.filter(
        status='COMPLETED'
    ).aggregate(
        total=Sum('fees__total_fees_usd')
    )['total'] or 0

    # This week's stats
    week_payments = Payment.objects.filter(created_at__gte=week_ago).count()
    week_revenue = Payment.objects.filter(
        status='COMPLETED',
        created_at__gte=week_ago
    ).aggregate(
        total=Sum('fees__total_fees_usd')
    )['total'] or 0

    # This month's stats
    month_payments = Payment.objects.filter(created_at__gte=month_ago).count()
    month_revenue = Payment.objects.filter(
        status='COMPLETED',
        created_at__gte=month_ago
    ).aggregate(
        total=Sum('fees__total_fees_usd')
    )['total'] or 0

    # User Statistics
    total_users = UserProfile.objects.count()
    verified_users = UserProfile.objects.filter(kyc_status='VERIFIED').count()
    pending_kyc = UserProfile.objects.filter(kyc_status='PENDING').count()
    blocked_users = UserProfile.objects.filter(is_blocked=True).count()

    # Fraud Statistics
    open_fraud_alerts = FraudAlert.objects.filter(status='OPEN').count()
    critical_alerts = FraudAlert.objects.filter(
        severity='CRITICAL',
        status__in=['OPEN', 'INVESTIGATING']
    ).count()

    # Recent Payments
    recent_payments = Payment.objects.select_related('user').order_by('-created_at')[:10]

    # Recent Fraud Alerts
    recent_alerts = FraudAlert.objects.select_related(
        'user', 'payment'
    ).filter(
        status='OPEN'
    ).order_by('-created_at')[:10]

    # Top users by transaction volume
    top_users = Payment.objects.filter(
        status='COMPLETED'
    ).values(
        'user__username', 'user__email'
    ).annotate(
        total_payments=Count('id'),
        total_amount=Sum('amount_usd')
    ).order_by('-total_amount')[:10]

    context = {
        # Overall stats
        'total_payments': total_payments,
        'completed_payments': completed_payments,
        'failed_payments': failed_payments,
        'pending_payments': pending_payments,
        'total_revenue': total_revenue,
        'avg_payment_amount': Payment.objects.filter(
            status='COMPLETED'
        ).aggregate(Avg('amount_usd'))['amount_usd__avg'] or 0,

        # Time-based stats
        'week_payments': week_payments,
        'week_revenue': week_revenue,
        'month_payments': month_payments,
        'month_revenue': month_revenue,

        # User stats
        'total_users': total_users,
        'verified_users': verified_users,
        'pending_kyc': pending_kyc,
        'blocked_users': blocked_users,

        # Fraud stats
        'open_fraud_alerts': open_fraud_alerts,
        'critical_alerts': critical_alerts,

        # Recent data
        'recent_payments': recent_payments,
        'recent_alerts': recent_alerts,
        'top_users': top_users,
    }

    return render(request, 'admin/dashboard.html', context)


@staff_member_required
def fraud_monitoring(request):
    """Fraud monitoring dashboard"""

    # Fraud alert statistics
    alerts_by_severity = FraudAlert.objects.values('severity').annotate(
        count=Count('id')
    )

    alerts_by_type = FraudAlert.objects.values('alert_type').annotate(
        count=Count('id')
    ).order_by('-count')

    # Users with most alerts
    users_with_alerts = FraudAlert.objects.values(
        'user__username', 'user__email'
    ).annotate(
        alert_count=Count('id'),
        critical_count=Count('id', filter=Q(severity='CRITICAL'))
    ).order_by('-alert_count')[:20]

    # Recent high-severity alerts
    high_severity_alerts = FraudAlert.objects.filter(
        severity__in=['HIGH', 'CRITICAL'],
        status__in=['OPEN', 'INVESTIGATING']
    ).select_related('user', 'payment').order_by('-created_at')[:20]

    context = {
        'alerts_by_severity': alerts_by_severity,
        'alerts_by_type': alerts_by_type,
        'users_with_alerts': users_with_alerts,
        'high_severity_alerts': high_severity_alerts,
    }

    return render(request, 'admin/fraud_monitoring.html', context)