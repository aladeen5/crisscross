"""
payments/serializers.py - Django REST Framework serializers
"""
from rest_framework import serializers
from django.contrib.auth.models import User
from decimal import Decimal
from .models import (
    Payment, Transaction, FeeRecord, WithdrawalLimit,
    FraudAlert, UserProfile, PartnerWallet
)


class UserProfileSerializer(serializers.ModelSerializer):
    """User profile with KYC status"""
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'username', 'email', 'kyc_status', 'primary_mpesa_number',
            'mpesa_name', 'usdc_wallet_address', 'is_blocked',
            'kyc_verified_at', 'created_at'
        ]
        read_only_fields = ['kyc_status', 'kyc_verified_at', 'is_blocked', 'created_at']


class WithdrawalLimitSerializer(serializers.ModelSerializer):
    """Withdrawal limits status"""
    remaining_daily = serializers.SerializerMethodField()
    remaining_weekly = serializers.SerializerMethodField()
    remaining_monthly = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()

    class Meta:
        model = WithdrawalLimit
        fields = [
            'daily_count', 'weekly_count', 'monthly_count',
            'remaining_daily', 'remaining_weekly', 'remaining_monthly',
            'can_withdraw', 'daily_reset_at', 'weekly_reset_at', 'monthly_reset_at'
        ]

    def get_remaining_daily(self, obj):
        obj.reset_if_needed()
        return obj.MAX_DAILY - obj.daily_count

    def get_remaining_weekly(self, obj):
        obj.reset_if_needed()
        return obj.MAX_WEEKLY - obj.weekly_count

    def get_remaining_monthly(self, obj):
        obj.reset_if_needed()
        return obj.MAX_MONTHLY - obj.monthly_count

    def get_can_withdraw(self, obj):
        return obj.can_withdraw()


class FeeRecordSerializer(serializers.ModelSerializer):
    """Fee breakdown for a payment"""

    class Meta:
        model = FeeRecord
        fields = [
            'withdrawal_fee', 'fx_spread', 'total_fees',
            'withdrawal_fee_usd', 'fx_spread_usd', 'total_fees_usd',
            'net_amount_usd', 'net_amount_kes'
        ]


class TransactionSerializer(serializers.ModelSerializer):
    """Individual transaction details"""

    class Meta:
        model = Transaction
        fields = [
            'id', 'transaction_type', 'amount', 'currency',
            'external_id', 'blockchain_hash', 'status',
            'metadata', 'created_at', 'completed_at'
        ]


class PaymentDetailSerializer(serializers.ModelSerializer):
    """Detailed payment information with fees and transactions"""
    fees = FeeRecordSerializer(read_only=True)
    transactions = TransactionSerializer(many=True, read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'user_email', 'amount_usd', 'amount_kes', 'fx_rate',
            'recipient_phone', 'recipient_name', 'status', 'status_display',
            'status_message', 'circle_transfer_id', 'yellowcard_payout_id',
            'created_at', 'updated_at', 'usdc_received_at', 'completed_at',
            'fees', 'transactions'
        ]


class PaymentListSerializer(serializers.ModelSerializer):
    """Simplified payment list"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'amount_usd', 'amount_kes', 'recipient_name',
            'recipient_phone', 'status', 'status_display',
            'created_at', 'completed_at'
        ]


class PaymentInitiateSerializer(serializers.Serializer):
    """Validate payment initiation request"""
    amount_usd = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('10.00'),
        max_value=Decimal('500.00'),
        error_messages={
            'min_value': 'Minimum amount is $10.00',
            'max_value': 'Maximum amount is $500.00'
        }
    )
    recipient_phone = serializers.CharField(
        max_length=20,
        help_text="M-PESA number with country code (e.g., +254712345678)"
    )
    recipient_name = serializers.CharField(max_length=255)

    def validate_amount_usd(self, value):
        """Ensure amount is a Decimal"""
        return Decimal(str(value))

    def validate_recipient_phone(self, value):
        """Validate M-PESA number format"""
        # Remove spaces and dashes
        phone = value.replace(' ', '').replace('-', '')

        # Check if starts with + and has digits
        if not phone.startswith('+'):
            raise serializers.ValidationError(
                "Phone number must start with country code (e.g., +254)"
            )

        # Remove + and check if rest are digits
        if not phone[1:].isdigit():
            raise serializers.ValidationError(
                "Phone number must contain only digits after country code"
            )

        # Check length (Kenya numbers are typically +254XXXXXXXXX = 13 chars)
        if len(phone) < 10 or len(phone) > 15:
            raise serializers.ValidationError(
                "Invalid phone number length"
            )

        return phone


class FraudAlertSerializer(serializers.ModelSerializer):
    """Fraud alert details"""
    user_email = serializers.EmailField(source='user.email', read_only=True)
    payment_id = serializers.UUIDField(source='payment.id', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = FraudAlert
        fields = [
            'id', 'user_email', 'payment_id', 'alert_type',
            'severity', 'severity_display', 'description',
            'auto_blocked', 'status', 'status_display',
            'metadata', 'created_at'
        ]


class UpdateProfileSerializer(serializers.Serializer):
    """Update user M-PESA details"""
    primary_mpesa_number = serializers.CharField(
        max_length=20,
        required=True
    )
    mpesa_name = serializers.CharField(
        max_length=255,
        required=True
    )

    def validate_primary_mpesa_number(self, value):
        """Validate M-PESA number"""
        phone = value.replace(' ', '').replace('-', '')

        if not phone.startswith('+'):
            raise serializers.ValidationError(
                "Phone number must start with country code (e.g., +254)"
            )

        if not phone[1:].isdigit():
            raise serializers.ValidationError(
                "Phone number must contain only digits after country code"
            )

        return phone