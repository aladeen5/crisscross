from django.db import models
from django.contrib.auth.models import User
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from decimal import Decimal
import uuid

# Create your models here.
user = get_user_model()

class PartnerWallet(models.Model):
    """Platform's receiving wallets for different partners"""
    PARTNER_CHOICES = [
        ('CIRCLE', 'Circle'),
        ('Yellowcard', 'Yellowcard'),
    ]

    partner = models.CharField(max_length=25, choices=PARTNER_CHOICES)
    wallet_address = models.CharField(max_length=250, unique=True)
    currency = models.CharField(max_length=10, default='USDC')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'partner_wallets'
        unique_together = ['partner', 'currency']

    def __str__(self):
        return f"{self.partner} - {self.wallet_address[:10]}..."


class Payment(models.Model):
    """Main payment record tracking full payment lifecycle"""
    STATUS_CHOICES = [
        ('INITIATED', 'Initiated'),
        ('USDC_RECEIVED', 'USDC Received'),
        ('CONVERSION_PENDING', 'Conversion Pending'),
        ('CONVERSION_COMPLETE', 'Conversion Complete'),
        ('PAYOUT_PENDING', 'Payout Pending'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='payments')

    # Amount details
    amount_usd = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('10.00')), MaxValueValidator(Decimal('500.00'))]
    )
    amount_kes = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    fx_rate = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)

    # Recipient details
    recipient_phone = models.CharField(max_length=20, help_text="M-PESA number")
    recipient_name = models.CharField(max_length=255)

    # Status tracking
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='INITIATED')
    status_message = models.TextField(blank=True)

    # Partner references
    partner_wallet = models.ForeignKey(PartnerWallet, on_delete=models.PROTECT, null=True)
    circle_transfer_id = models.CharField(max_length=255, blank=True)
    yellowcard_payout_id = models.CharField(max_length=255, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    usdc_received_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['recipient_phone']),
        ]

    def __str__(self):
        return f"Payment {self.id} - ${self.amount_usd} - {self.status}"

    def is_completed(self):
        return self.status == 'COMPLETED'

    def is_failed(self):
        return self.status == 'FAILED'

    def can_cancel(self):
        return self.status in ['INITIATED', 'USDC_RECEIVED']


class Transaction(models.Model):
    """Individual blockchain/partner transactions"""
    TRANSACTION_TYPES = [
        ('USDC_DEPOSIT', 'USDC Deposit'),
        ('KES_CONVERSION', 'KES Conversion'),
        ('KES_PAYOUT', 'KES Payout'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='transactions')

    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10)

    # External references
    external_id = models.CharField(max_length=255, blank=True, help_text="Partner's transaction ID")
    blockchain_hash = models.CharField(max_length=255, blank=True)

    status = models.CharField(max_length=20, default='PENDING')
    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'transactions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment', 'transaction_type']),
            models.Index(fields=['external_id']),
        ]

    def __str__(self):
        return f"{self.transaction_type} - {self.amount} {self.currency}"


class FeeRecord(models.Model):
    """Transparent fee breakdown for each payment"""
    payment = models.OneToOneField(Payment, on_delete=models.CASCADE, related_name='fees')

    # Fee components
    withdrawal_fee = models.DecimalField(max_digits=10, decimal_places=2, help_text="1.5% withdrawal fee")
    fx_spread = models.DecimalField(max_digits=10, decimal_places=2, help_text="0.6% FX spread")
    total_fees = models.DecimalField(max_digits=10, decimal_places=2)

    # Fee breakdown in both currencies
    withdrawal_fee_usd = models.DecimalField(max_digits=10, decimal_places=2)
    fx_spread_usd = models.DecimalField(max_digits=10, decimal_places=2)
    total_fees_usd = models.DecimalField(max_digits=10, decimal_places=2)

    # Net amounts
    net_amount_usd = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount after fees")
    net_amount_kes = models.DecimalField(max_digits=12, decimal_places=2, help_text="Amount user receives")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'fee_records'

    def __str__(self):
        return f"Fees for {self.payment.id} - ${self.total_fees_usd}"


class WithdrawalLimit(models.Model):
    """Track withdrawal limits per user"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='withdrawal_limits')

    # Daily limits
    daily_count = models.IntegerField(default=0)
    daily_reset_at = models.DateTimeField(default=timezone.now)

    # Weekly limits
    weekly_count = models.IntegerField(default=0)
    weekly_reset_at = models.DateTimeField(default=timezone.now)

    # Monthly limits
    monthly_count = models.IntegerField(default=0)
    monthly_reset_at = models.DateTimeField(default=timezone.now)

    updated_at = models.DateTimeField(auto_now=True)

    # Limit thresholds
    MAX_DAILY = 3
    MAX_WEEKLY = 5
    MAX_MONTHLY = 10

    class Meta:
        db_table = 'withdrawal_limits'

    def __str__(self):
        return f"{self.user.email} - D:{self.daily_count}/W:{self.weekly_count}/M:{self.monthly_count}"

    def reset_if_needed(self):
        """Reset counters if periods have expired"""
        now = timezone.now()

        if now >= self.daily_reset_at:
            self.daily_count = 0
            self.daily_reset_at = now + timezone.timedelta(days=1)

        if now >= self.weekly_reset_at:
            self.weekly_count = 0
            self.weekly_reset_at = now + timezone.timedelta(weeks=1)

        if now >= self.monthly_reset_at:
            self.monthly_count = 0
            self.monthly_reset_at = now + timezone.timedelta(days=30)

        self.save()

    def can_withdraw(self):
        """Check if user can make another withdrawal"""
        self.reset_if_needed()
        return (
                self.daily_count < self.MAX_DAILY and
                self.weekly_count < self.MAX_WEEKLY and
                self.monthly_count < self.MAX_MONTHLY
        )

    def increment(self):
        """Increment all counters after successful withdrawal"""
        self.daily_count += 1
        self.weekly_count += 1
        self.monthly_count += 1
        self.save()

    def get_remaining(self):
        """Get remaining withdrawals for each period"""
        self.reset_if_needed()
        return {
            'daily': self.MAX_DAILY - self.daily_count,
            'weekly': self.MAX_WEEKLY - self.weekly_count,
            'monthly': self.MAX_MONTHLY - self.monthly_count,
        }


class FraudAlert(models.Model):
    """Track suspicious activities for manual review"""
    SEVERITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    ]

    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('INVESTIGATING', 'Investigating'),
        ('RESOLVED', 'Resolved'),
        ('FALSE_POSITIVE', 'False Positive'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='fraud_alerts')
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='fraud_alerts', null=True, blank=True)

    alert_type = models.CharField(max_length=50)
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES)
    description = models.TextField()

    # Auto-block flag
    auto_blocked = models.BooleanField(default=False)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='resolved_alerts')
    resolution_notes = models.TextField(blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'fraud_alerts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['severity', 'status']),
        ]

    def __str__(self):
        return f"{self.alert_type} - {self.severity} - {self.user.email}"


class UserProfile(models.Model):
    """Extended user profile for KYC and M-PESA details"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')

    # KYC details
    kyc_status = models.CharField(
        max_length=20,
        choices=[
            ('PENDING', 'Pending'),
            ('VERIFIED', 'Verified'),
            ('REJECTED', 'Rejected'),
        ],
        default='PENDING'
    )
    sumsub_applicant_id = models.CharField(max_length=255, blank=True)
    kyc_verified_at = models.DateTimeField(null=True, blank=True)

    # M-PESA details
    primary_mpesa_number = models.CharField(max_length=20, blank=True)
    mpesa_name = models.CharField(max_length=255, blank=True)

    # User wallet (for receiving USDC)
    usdc_wallet_address = models.CharField(max_length=255, blank=True)

    # Account status
    is_blocked = models.BooleanField(default=False)
    blocked_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'

    def __str__(self):
        return f"Profile: {self.user.email}"

    def is_verified(self):
        return self.kyc_status == 'VERIFIED'

    def can_transact(self):
        return self.is_verified() and not self.is_blocked
