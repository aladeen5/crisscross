from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import (
    Payment, Transaction, FeeRecord, WithdrawalLimit,
    FraudAlert, UserProfile, PartnerWallet
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'kyc_status_badge', 'primary_mpesa_number', 'is_blocked', 'created_at']
    list_filter = ['kyc_status', 'is_blocked', 'created_at']
    search_fields = ['user__username', 'user__email', 'primary_mpesa_number']
    readonly_fields = ['user', 'created_at', 'updated_at']

    fieldsets = (
        ('User Information', {
            'fields': ('user', 'created_at', 'updated_at')
        }),
        ('KYC Status', {
            'fields': ('kyc_status', 'sumsub_applicant_id', 'kyc_verified_at')
        }),
        ('M-PESA Details', {
            'fields': ('primary_mpesa_number', 'mpesa_name')
        }),
        ('Wallet', {
            'fields': ('usdc_wallet_address',)
        }),
        ('Account Status', {
            'fields': ('is_blocked', 'blocked_reason')
        }),
    )

    def kyc_status_badge(self, obj):
        colors = {
            'VERIFIED': 'green',
            'PENDING': 'orange',
            'REJECTED': 'red'
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            colors.get(obj.kyc_status, 'gray'),
            obj.kyc_status
        )

    kyc_status_badge.short_description = 'KYC Status'

    actions = ['verify_kyc', 'block_users', 'unblock_users']

    def verify_kyc(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(kyc_status='VERIFIED', kyc_verified_at=timezone.now())
        self.message_user(request, f'{count} users verified')

    verify_kyc.short_description = 'Verify KYC for selected users'

    def block_users(self, request, queryset):
        count = queryset.update(is_blocked=True, blocked_reason='Blocked by admin')
        self.message_user(request, f'{count} users blocked')

    block_users.short_description = 'Block selected users'

    def unblock_users(self, request, queryset):
        count = queryset.update(is_blocked=False, blocked_reason='')
        self.message_user(request, f'{count} users unblocked')

    unblock_users.short_description = 'Unblock selected users'


class TransactionInline(admin.TabularInline):
    model = Transaction
    extra = 0
    readonly_fields = ['transaction_type', 'amount', 'currency', 'status', 'external_id', 'created_at']
    can_delete = False


class FeeRecordInline(admin.StackedInline):
    model = FeeRecord
    extra = 0
    readonly_fields = [
        'withdrawal_fee', 'fx_spread', 'total_fees',
        'withdrawal_fee_usd', 'fx_spread_usd', 'total_fees_usd',
        'net_amount_usd', 'net_amount_kes'
    ]
    can_delete = False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user_link', 'amount_usd', 'amount_kes',
        'recipient_name', 'status_badge', 'created_at'
    ]
    list_filter = ['status', 'created_at', 'updated_at']
    search_fields = [
        'id', 'user__username', 'user__email',
        'recipient_name', 'recipient_phone',
        'circle_transfer_id', 'yellowcard_payout_id'
    ]
    readonly_fields = [
        'id', 'user', 'created_at', 'updated_at',
        'usdc_received_at', 'completed_at'
    ]

    fieldsets = (
        ('Payment Information', {
            'fields': ('id', 'user', 'status', 'status_message')
        }),
        ('Amounts', {
            'fields': ('amount_usd', 'amount_kes', 'fx_rate')
        }),
        ('Recipient', {
            'fields': ('recipient_name', 'recipient_phone')
        }),
        ('Partner References', {
            'fields': (
                'partner_wallet', 'circle_transfer_id',
                'yellowcard_payout_id'
            )
        }),
        ('Timeline', {
            'fields': (
                'created_at', 'updated_at',
                'usdc_received_at', 'completed_at'
            )
        }),
    )

    inlines = [TransactionInline, FeeRecordInline]

    def user_link(self, obj):
        url = reverse('admin:auth_user_change', args=[obj.user.id])
        return format_html('<a href="{}">{}</a>', url, obj.user.username)

    user_link.short_description = 'User'

    def status_badge(self, obj):
        colors = {
            'COMPLETED': 'green',
            'FAILED': 'red',
            'INITIATED': 'blue',
            'PAYOUT_PENDING': 'orange',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            colors.get(obj.status, 'gray'),
            obj.get_status_display()
        )

    status_badge.short_description = 'Status'

    actions = ['mark_as_failed', 'retry_payment']

    def mark_as_failed(self, request, queryset):
        count = queryset.update(status='FAILED', status_message='Marked as failed by admin')
        self.message_user(request, f'{count} payments marked as failed')

    mark_as_failed.short_description = 'Mark as failed'

    def retry_payment(self, request, queryset):
        from .services import PaymentService
        for payment in queryset:
            if payment.status == 'FAILED':
                payment.status = 'INITIATED'
                payment.status_message = 'Retrying payment'
                payment.save()
        self.message_user(request, f'{queryset.count()} payments set to retry')

    retry_payment.short_description = 'Retry failed payments'


@admin.register(FraudAlert)
class FraudAlertAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user_link', 'alert_type', 'severity_badge',
        'auto_blocked', 'status_badge', 'created_at'
    ]
    list_filter = ['severity', 'status', 'auto_blocked', 'alert_type', 'created_at']
    search_fields = ['user__username', 'user__email', 'description', 'alert_type']
    readonly_fields = ['id', 'user', 'payment', 'created_at', 'metadata']

    fieldsets = (
        ('Alert Information', {
            'fields': ('id', 'user', 'payment', 'created_at')
        }),
        ('Alert Details', {
            'fields': ('alert_type', 'severity', 'description', 'metadata')
        }),
        ('Action', {
            'fields': ('auto_blocked', 'status', 'resolved_by', 'resolution_notes', 'resolved_at')
        }),
    )

    def user_link(self, obj):
        url = reverse('admin:auth_user_change', args=[obj.user.id])
        return format_html('<a href="{}">{}</a>', url, obj.user.username)

    user_link.short_description = 'User'

    def severity_badge(self, obj):
        colors = {
            'LOW': '#28a745',
            'MEDIUM': '#ffc107',
            'HIGH': '#fd7e14',
            'CRITICAL': '#dc3545'
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px; font-weight: bold;">{}</span>',
            colors.get(obj.severity, 'gray'),
            obj.severity
        )

    severity_badge.short_description = 'Severity'

    def status_badge(self, obj):
        colors = {
            'OPEN': '#dc3545',
            'INVESTIGATING': '#ffc107',
            'RESOLVED': '#28a745',
            'FALSE_POSITIVE': '#6c757d'
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 3px;">{}</span>',
            colors.get(obj.status, 'gray'),
            obj.get_status_display()
        )

    status_badge.short_description = 'Status'

    actions = ['mark_investigating', 'mark_resolved', 'mark_false_positive']

    def mark_investigating(self, request, queryset):
        count = queryset.update(status='INVESTIGATING')
        self.message_user(request, f'{count} alerts marked as investigating')

    mark_investigating.short_description = 'Mark as investigating'

    def mark_resolved(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(
            status='RESOLVED',
            resolved_by=request.user,
            resolved_at=timezone.now()
        )
        self.message_user(request, f'{count} alerts marked as resolved')

    mark_resolved.short_description = 'Mark as resolved'

    def mark_false_positive(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(
            status='FALSE_POSITIVE',
            resolved_by=request.user,
            resolved_at=timezone.now()
        )
        self.message_user(request, f'{count} alerts marked as false positive')

    mark_false_positive.short_description = 'Mark as false positive'


@admin.register(WithdrawalLimit)
class WithdrawalLimitAdmin(admin.ModelAdmin):
    list_display = [
        'user', 'daily_count', 'weekly_count', 'monthly_count',
        'daily_reset_at', 'updated_at'
    ]
    list_filter = ['daily_reset_at', 'weekly_reset_at', 'monthly_reset_at']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['user', 'updated_at']

    actions = ['reset_limits']

    def reset_limits(self, request, queryset):
        from django.utils import timezone
        for limit in queryset:
            limit.daily_count = 0
            limit.weekly_count = 0
            limit.monthly_count = 0
            limit.daily_reset_at = timezone.now() + timezone.timedelta(days=1)
            limit.weekly_reset_at = timezone.now() + timezone.timedelta(weeks=1)
            limit.monthly_reset_at = timezone.now() + timezone.timedelta(days=30)
            limit.save()
        self.message_user(request, f'{queryset.count()} limits reset')

    reset_limits.short_description = 'Reset withdrawal limits'


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'payment_link', 'transaction_type',
        'amount', 'currency', 'status', 'created_at'
    ]
    list_filter = ['transaction_type', 'status', 'currency', 'created_at']
    search_fields = ['id', 'payment__id', 'external_id', 'blockchain_hash']
    readonly_fields = ['id', 'payment', 'created_at', 'completed_at']

    def payment_link(self, obj):
        url = reverse('admin:payments_payment_change', args=[obj.payment.id])
        return format_html('<a href="{}">{}</a>', url, obj.payment.id)

    payment_link.short_description = 'Payment'


@admin.register(PartnerWallet)
class PartnerWalletAdmin(admin.ModelAdmin):
    list_display = ['partner', 'currency', 'wallet_address_short', 'is_active', 'created_at']
    list_filter = ['partner', 'currency', 'is_active']
    search_fields = ['wallet_address', 'partner']

    def wallet_address_short(self, obj):
        return f"{obj.wallet_address[:10]}...{obj.wallet_address[-8:]}"

    wallet_address_short.short_description = 'Wallet Address'


# Customize admin site headers
admin.site.site_header = "PaymentHub Admin"
admin.site.site_title = "PaymentHub Admin Portal"
admin.site.index_title = "Welcome to PaymentHub Administration"