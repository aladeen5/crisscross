"""
payments/services.py - Core business logic for payment operations
"""
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from decimal import Decimal
from datetime import timedelta
from collections import Counter
import logging

from .models import (
    Payment, Transaction, FeeRecord, WithdrawalLimit,
    FraudAlert, UserProfile, PartnerWallet
)

logger = logging.getLogger(__name__)


class FeeCalculationService:
    """Calculate all fees and spreads"""

    WITHDRAWAL_FEE_PERCENT = Decimal('1.5')  # 1.5%
    FX_SPREAD_PERCENT = Decimal('0.6')  # 0.6%

    @classmethod
    def calculate_fees(cls, amount_usd, fx_rate):
        """
        Calculate all fees and net amounts

        Args:
            amount_usd: Amount in USD
            fx_rate: USD to KES exchange rate

        Returns:
            dict with fee breakdown
        """
        amount_usd = Decimal(str(amount_usd))
        fx_rate = Decimal(str(fx_rate))

        # Calculate fees in USD
        withdrawal_fee_usd = amount_usd * (cls.WITHDRAWAL_FEE_PERCENT / 100)
        fx_spread_usd = amount_usd * (cls.FX_SPREAD_PERCENT / 100)
        total_fees_usd = withdrawal_fee_usd + fx_spread_usd

        # Net amount after fees
        net_amount_usd = amount_usd - total_fees_usd

        # Apply FX spread to rate (reduce rate by spread %)
        effective_fx_rate = fx_rate * (1 - (cls.FX_SPREAD_PERCENT / 100))

        # Convert to KES
        gross_amount_kes = amount_usd * fx_rate
        net_amount_kes = net_amount_usd * effective_fx_rate

        withdrawal_fee_kes = withdrawal_fee_usd * fx_rate
        fx_spread_kes = gross_amount_kes - (net_amount_usd * fx_rate)
        total_fees_kes = withdrawal_fee_kes + fx_spread_kes

        return {
            'withdrawal_fee_usd': withdrawal_fee_usd.quantize(Decimal('0.01')),
            'fx_spread_usd': fx_spread_usd.quantize(Decimal('0.01')),
            'total_fees_usd': total_fees_usd.quantize(Decimal('0.01')),
            'net_amount_usd': net_amount_usd.quantize(Decimal('0.01')),
            'withdrawal_fee_kes': withdrawal_fee_kes.quantize(Decimal('0.01')),
            'fx_spread_kes': fx_spread_kes.quantize(Decimal('0.01')),
            'total_fees_kes': total_fees_kes.quantize(Decimal('0.01')),
            'net_amount_kes': net_amount_kes.quantize(Decimal('0.01')),
            'effective_fx_rate': effective_fx_rate.quantize(Decimal('0.0001')),
        }


class FraudDetectionService:
    """Detect and flag suspicious payment patterns"""

    @classmethod
    def check_payment(cls, user, amount_usd, recipient_phone):
        """
        Check for fraud patterns before processing payment

        Returns:
            tuple: (is_allowed, alerts_triggered)
        """
        alerts = []
        is_blocked = False

        # Check 1: Repeated same amount
        repeated_amount_alert = cls._check_repeated_amounts(user, amount_usd)
        if repeated_amount_alert:
            alerts.append(repeated_amount_alert)
            if repeated_amount_alert['severity'] == 'CRITICAL':
                is_blocked = True

        # Check 2: Multiple different recipients
        multiple_recipients_alert = cls._check_multiple_recipients(user)
        if multiple_recipients_alert:
            alerts.append(multiple_recipients_alert)
            if multiple_recipients_alert['severity'] == 'CRITICAL':
                is_blocked = True

        # Check 3: First large withdrawal
        large_withdrawal_alert = cls._check_first_large_withdrawal(user, amount_usd)
        if large_withdrawal_alert:
            alerts.append(large_withdrawal_alert)

        # Check 4: Round number pattern
        round_number_alert = cls._check_round_numbers(user)
        if round_number_alert:
            alerts.append(round_number_alert)

        return (not is_blocked, alerts)

    @classmethod
    def _check_repeated_amounts(cls, user, amount_usd):
        """Check for same amount repeated rapidly"""
        # Look at last 2 hours
        time_window = timezone.now() - timedelta(hours=2)
        recent_payments = Payment.objects.filter(
            user=user,
            created_at__gte=time_window,
            status__in=['COMPLETED', 'PAYOUT_PENDING', 'CONVERSION_PENDING']
        )

        # Check for similar amounts (within 2%)
        tolerance = Decimal('0.02')
        similar_amounts = 0

        for payment in recent_payments:
            diff_percent = abs(payment.amount_usd - amount_usd) / amount_usd
            if diff_percent <= tolerance:
                similar_amounts += 1

        if similar_amounts >= 3:
            return {
                'alert_type': 'REPEATED_AMOUNT',
                'severity': 'CRITICAL',
                'description': f'Same amount (${amount_usd}) repeated {similar_amounts} times in 2 hours',
                'auto_blocked': True,
                'metadata': {
                    'amount': str(amount_usd),
                    'count': similar_amounts,
                    'time_window_hours': 2
                }
            }
        elif similar_amounts >= 2:
            return {
                'alert_type': 'REPEATED_AMOUNT',
                'severity': 'MEDIUM',
                'description': f'Amount ${amount_usd} repeated {similar_amounts} times',
                'auto_blocked': False,
                'metadata': {'amount': str(amount_usd), 'count': similar_amounts}
            }

        return None

    @classmethod
    def _check_multiple_recipients(cls, user):
        """Check for multiple different M-PESA numbers"""
        # Look at last 24 hours
        time_window = timezone.now() - timedelta(hours=24)
        recent_payments = Payment.objects.filter(
            user=user,
            created_at__gte=time_window
        ).values_list('recipient_phone', flat=True)

        unique_recipients = set(recent_payments)

        if len(unique_recipients) >= 5:
            return {
                'alert_type': 'MULTIPLE_RECIPIENTS',
                'severity': 'CRITICAL',
                'description': f'{len(unique_recipients)} different M-PESA numbers in 24 hours',
                'auto_blocked': True,
                'metadata': {
                    'recipient_count': len(unique_recipients),
                    'recipients': list(unique_recipients)
                }
            }
        elif len(unique_recipients) >= 3:
            return {
                'alert_type': 'MULTIPLE_RECIPIENTS',
                'severity': 'MEDIUM',
                'description': f'{len(unique_recipients)} different M-PESA numbers used',
                'auto_blocked': False,
                'metadata': {'recipient_count': len(unique_recipients)}
            }

        return None

    @classmethod
    def _check_first_large_withdrawal(cls, user, amount_usd):
        """Flag first withdrawal over $300"""
        payment_count = Payment.objects.filter(
            user=user,
            status='COMPLETED'
        ).count()

        if payment_count == 0 and amount_usd > 300:
            return {
                'alert_type': 'FIRST_LARGE_WITHDRAWAL',
                'severity': 'MEDIUM',
                'description': f'First withdrawal is ${amount_usd} (over $300)',
                'auto_blocked': False,
                'metadata': {'amount': str(amount_usd)}
            }

        return None

    @classmethod
    def _check_round_numbers(cls, user):
        """Check for repeated round number withdrawals"""
        recent_payments = Payment.objects.filter(
            user=user,
            created_at__gte=timezone.now() - timedelta(days=7)
        ).values_list('amount_usd', flat=True)

        round_numbers = [amt for amt in recent_payments if amt % 100 == 0]

        if len(round_numbers) >= 3:
            return {
                'alert_type': 'ROUND_NUMBERS',
                'severity': 'LOW',
                'description': f'{len(round_numbers)} round number withdrawals in 7 days',
                'auto_blocked': False,
                'metadata': {'count': len(round_numbers), 'amounts': [str(amt) for amt in round_numbers]}
            }

        return None

    @classmethod
    def create_fraud_alerts(cls, user, payment, alerts):
        """Create fraud alert records"""
        created_alerts = []

        for alert_data in alerts:
            fraud_alert = FraudAlert.objects.create(
                user=user,
                payment=payment,
                alert_type=alert_data['alert_type'],
                severity=alert_data['severity'],
                description=alert_data['description'],
                auto_blocked=alert_data['auto_blocked'],
                metadata=alert_data.get('metadata', {})
            )
            created_alerts.append(fraud_alert)

        return created_alerts


class WithdrawalLimitService:
    """Manage user withdrawal limits"""

    @classmethod
    def check_limits(cls, user):
        """
        Check if user can make a withdrawal

        Returns:
            tuple: (can_withdraw, limit_info)
        """
        limit, created = WithdrawalLimit.objects.get_or_create(user=user)

        can_withdraw = limit.can_withdraw()
        remaining = limit.get_remaining()

        limit_info = {
            'can_withdraw': can_withdraw,
            'remaining': remaining,
            'next_reset': {
                'daily': limit.daily_reset_at,
                'weekly': limit.weekly_reset_at,
                'monthly': limit.monthly_reset_at,
            }
        }

        return (can_withdraw, limit_info)

    @classmethod
    def increment_limits(cls, user):
        """Increment withdrawal count after successful withdrawal"""
        limit, created = WithdrawalLimit.objects.get_or_create(user=user)
        limit.increment()


class PaymentService:
    """Orchestrate the full payment flow"""

    @classmethod
    @transaction.atomic
    def initiate_payment(cls, user, amount_usd, recipient_phone, recipient_name):
        """
        Initiate a new payment

        Args:
            user: User making the payment
            amount_usd: Amount in USD (10-500)
            recipient_phone: M-PESA number
            recipient_name: Recipient's name

        Returns:
            Payment object or raises ValidationError
        """
        # Validate user can transact
        if not user.profile.can_transact():
            raise ValidationError("Account not verified or blocked. Complete KYC to continue.")

        # Check withdrawal limits
        can_withdraw, limit_info = WithdrawalLimitService.check_limits(user)
        if not can_withdraw:
            remaining = limit_info['remaining']
            raise ValidationError(
                f"Withdrawal limit reached. Remaining: {remaining['daily']} daily, "
                f"{remaining['weekly']} weekly, {remaining['monthly']} monthly."
            )

        # Fraud detection
        is_allowed, fraud_alerts = FraudDetectionService.check_payment(
            user, amount_usd, recipient_phone
        )

        if not is_allowed:
            raise ValidationError(
                "Payment blocked due to suspicious activity. Please contact support."
            )

        # Get active partner wallet
        partner_wallet = PartnerWallet.objects.filter(
            partner='CIRCLE',
            is_active=True
        ).first()

        if not partner_wallet:
            raise ValidationError("Service temporarily unavailable. Please try again later.")

        # Create payment
        payment = Payment.objects.create(
            user=user,
            amount_usd=amount_usd,
            recipient_phone=recipient_phone,
            recipient_name=recipient_name,
            partner_wallet=partner_wallet,
            status='INITIATED',
            status_message='Payment initiated. Waiting for USDC deposit.'
        )

        # Create fraud alerts if any
        if fraud_alerts:
            FraudDetectionService.create_fraud_alerts(user, payment, fraud_alerts)

        logger.info(f"Payment {payment.id} initiated by {user.email} for ${amount_usd}")

        return payment

    @classmethod
    @transaction.atomic
    def process_usdc_received(cls, payment, circle_transfer_id, blockchain_hash):
        """
        Process USDC receipt from user

        This would be called after Circle webhook confirms USDC receipt
        """
        if payment.status != 'INITIATED':
            raise ValidationError(f"Payment status is {payment.status}, expected INITIATED")

        # Update payment
        payment.status = 'USDC_RECEIVED'
        payment.status_message = 'USDC received. Starting conversion to KES.'
        payment.circle_transfer_id = circle_transfer_id
        payment.usdc_received_at = timezone.now()
        payment.save()

        # Create transaction record
        Transaction.objects.create(
            payment=payment,
            transaction_type='USDC_DEPOSIT',
            amount=payment.amount_usd,
            currency='USDC',
            external_id=circle_transfer_id,
            blockchain_hash=blockchain_hash,
            status='COMPLETED',
            completed_at=timezone.now()
        )

        logger.info(f"USDC received for payment {payment.id}")

        # Automatically trigger conversion
        return cls.convert_to_kes(payment)

    @classmethod
    @transaction.atomic
    def convert_to_kes(cls, payment, fx_rate=None):
        """
        Convert USDC to KES

        In production, this would call Yellow Card API
        For MVP, we simulate with current market rate
        """
        if payment.status != 'USDC_RECEIVED':
            raise ValidationError(f"Payment status is {payment.status}, expected USDC_RECEIVED")

        # Get FX rate (in production, fetch from Yellow Card or market API)
        if fx_rate is None:
            fx_rate = cls._get_current_fx_rate()

        # Calculate fees
        fee_breakdown = FeeCalculationService.calculate_fees(
            payment.amount_usd,
            fx_rate
        )

        # Update payment with FX details
        payment.fx_rate = fx_rate
        payment.amount_kes = fee_breakdown['net_amount_kes']
        payment.status = 'CONVERSION_COMPLETE'
        payment.status_message = f'Converted to KES at rate {fx_rate}. Ready for payout.'
        payment.save()

        # Create fee record
        FeeRecord.objects.create(
            payment=payment,
            withdrawal_fee=fee_breakdown['withdrawal_fee_kes'],
            fx_spread=fee_breakdown['fx_spread_kes'],
            total_fees=fee_breakdown['total_fees_kes'],
            withdrawal_fee_usd=fee_breakdown['withdrawal_fee_usd'],
            fx_spread_usd=fee_breakdown['fx_spread_usd'],
            total_fees_usd=fee_breakdown['total_fees_usd'],
            net_amount_usd=fee_breakdown['net_amount_usd'],
            net_amount_kes=fee_breakdown['net_amount_kes']
        )

        # Create conversion transaction
        Transaction.objects.create(
            payment=payment,
            transaction_type='KES_CONVERSION',
            amount=payment.amount_kes,
            currency='KES',
            status='COMPLETED',
            completed_at=timezone.now(),
            metadata={'fx_rate': str(fx_rate)}
        )

        logger.info(f"Payment {payment.id} converted to KES {payment.amount_kes}")

        # Automatically trigger payout
        return cls.payout_to_mpesa(payment)

    @classmethod
    @transaction.atomic
    def payout_to_mpesa(cls, payment):
        """
        Send KES to recipient's M-PESA

        In production, this calls Yellow Card payout API
        """
        if payment.status != 'CONVERSION_COMPLETE':
            raise ValidationError(f"Payment status is {payment.status}, expected CONVERSION_COMPLETE")

        # In production: Call Yellow Card API
        # For MVP: Simulate successful payout
        yellowcard_payout_id = f"YC_{payment.id.hex[:12]}"

        payment.status = 'PAYOUT_PENDING'
        payment.status_message = f'Sending KES {payment.amount_kes} to {payment.recipient_phone}'
        payment.yellowcard_payout_id = yellowcard_payout_id
        payment.save()

        # Create payout transaction
        Transaction.objects.create(
            payment=payment,
            transaction_type='KES_PAYOUT',
            amount=payment.amount_kes,
            currency='KES',
            external_id=yellowcard_payout_id,
            status='PENDING'
        )

        logger.info(f"Payment {payment.id} payout initiated to M-PESA {payment.recipient_phone}")

        return payment

    @classmethod
    @transaction.atomic
    def complete_payment(cls, payment):
        """
        Mark payment as completed after Yellow Card confirms payout

        This would be called from Yellow Card webhook
        """
        if payment.status != 'PAYOUT_PENDING':
            raise ValidationError(f"Payment status is {payment.status}, expected PAYOUT_PENDING")

        payment.status = 'COMPLETED'
        payment.status_message = f'Successfully sent KES {payment.amount_kes} to {payment.recipient_phone}'
        payment.completed_at = timezone.now()
        payment.save()

        # Update payout transaction
        payout_tx = payment.transactions.filter(transaction_type='KES_PAYOUT').first()
        if payout_tx:
            payout_tx.status = 'COMPLETED'
            payout_tx.completed_at = timezone.now()
            payout_tx.save()

        # Increment withdrawal limits
        WithdrawalLimitService.increment_limits(payment.user)

        logger.info(f"Payment {payment.id} completed successfully")

        return payment

    @classmethod
    @transaction.atomic
    def fail_payment(cls, payment, reason):
        """Mark payment as failed"""
        payment.status = 'FAILED'
        payment.status_message = f'Payment failed: {reason}'
        payment.save()

        logger.error(f"Payment {payment.id} failed: {reason}")

        return payment

    @staticmethod
    def _get_current_fx_rate():
        """
        Get current USD to KES exchange rate

        In production: Fetch from Yellow Card API
        For MVP: Return simulated rate
        """
        from django.conf import settings
        from .integrations import get_yellowcard_client

        # Use mock for development
        use_mock = getattr(settings, 'USE_MOCK_INTEGRATIONS', True)
        yellowcard = get_yellowcard_client(use_mock=use_mock)

        # Get rate from Yellow Card (or mock)
        _, fx_rate = yellowcard.convert_usdc_to_kes(Decimal('1.00'))
        return fx_rate

    @classmethod
    def get_payment_summary(cls, payment):
        """Get comprehensive payment summary with fees"""
        summary = {
            'payment_id': str(payment.id),
            'status': payment.status,
            'amount_usd': payment.amount_usd,
            'amount_kes': payment.amount_kes,
            'recipient': {
                'name': payment.recipient_name,
                'phone': payment.recipient_phone
            },
            'created_at': payment.created_at,
            'completed_at': payment.completed_at,
        }

        # Add fee breakdown if available
        if hasattr(payment, 'fees'):
            fees = payment.fees
            summary['fees'] = {
                'withdrawal_fee_usd': fees.withdrawal_fee_usd,
                'fx_spread_usd': fees.fx_spread_usd,
                'total_fees_usd': fees.total_fees_usd,
                'net_amount_usd': fees.net_amount_usd,
                'net_amount_kes': fees.net_amount_kes,
            }

        return summary