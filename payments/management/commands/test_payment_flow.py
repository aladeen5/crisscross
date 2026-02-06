"""
payments/management/commands/test_payment_flow.py

Complete end-to-end payment flow test

Usage: python manage.py test_payment_flow
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from decimal import Decimal
from payments.models import UserProfile, WithdrawalLimit, PartnerWallet
from payments.services import PaymentService


class Command(BaseCommand):
    help = 'Test complete payment flow from initiation to completion'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Testing Complete Payment Flow...\n'))

        # Step 1: Create or get test user
        user = self.create_test_user()

        # Step 2: Ensure partner wallet exists
        self.ensure_partner_wallet()

        # Step 3: Initiate payment
        payment = self.initiate_payment(user)

        # Step 4: Simulate USDC received
        payment = self.simulate_usdc_received(payment)

        # Step 5: Conversion happens automatically
        self.stdout.write(self.style.SUCCESS(f'  Status: {payment.status}'))

        # Step 6: Complete payout
        payment = self.complete_payout(payment)

        # Step 7: Show summary
        self.show_summary(payment)

        self.stdout.write(self.style.SUCCESS('\n✅ Complete payment flow test passed!'))

    def create_test_user(self):
        self.stdout.write(self.style.HTTP_INFO('Step 1: Creating/Getting Test User'))

        user, created = User.objects.get_or_create(
            username='testuser',
            defaults={
                'email': 'test@example.com',
                'first_name': 'Test',
                'last_name': 'User'
            }
        )

        if created:
            user.set_password('testpass123')
            user.save()

        # Ensure profile exists
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.kyc_status = 'VERIFIED'
        profile.primary_mpesa_number = '+254712345678'
        profile.mpesa_name = 'Test User'
        profile.save()

        # Ensure withdrawal limit exists
        WithdrawalLimit.objects.get_or_create(user=user)

        self.stdout.write(f'✓ User ready: {user.username}')
        self.stdout.write(f'  - KYC Status: {profile.kyc_status}')
        self.stdout.write(f'  - M-PESA: {profile.primary_mpesa_number}\n')

        return user

    def ensure_partner_wallet(self):
        self.stdout.write(self.style.HTTP_INFO('Step 2: Ensuring Partner Wallet Exists'))

        wallet, created = PartnerWallet.objects.get_or_create(
            partner='CIRCLE',
            currency='USDC',
            defaults={
                'wallet_address': '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb',
                'is_active': True
            }
        )

        if created:
            self.stdout.write(f'✓ Partner wallet created: {wallet.wallet_address}')
        else:
            self.stdout.write(f'✓ Partner wallet exists: {wallet.wallet_address}')

        self.stdout.write('')

    def initiate_payment(self, user):
        self.stdout.write(self.style.HTTP_INFO('Step 3: Initiating Payment'))

        payment = PaymentService.initiate_payment(
            user=user,
            amount_usd=Decimal('100.00'),
            recipient_phone='+254798765432',
            recipient_name='Jane Recipient'
        )

        self.stdout.write(f'✓ Payment initiated: {payment.id}')
        self.stdout.write(f'  - Amount: ${payment.amount_usd}')
        self.stdout.write(f'  - Recipient: {payment.recipient_name}')
        self.stdout.write(f'  - Status: {payment.status}\n')

        return payment

    def simulate_usdc_received(self, payment):
        self.stdout.write(self.style.HTTP_INFO('Step 4: Simulating USDC Receipt'))

        payment = PaymentService.process_usdc_received(
            payment,
            circle_transfer_id=f'CIRCLE_{payment.id.hex[:12]}',
            blockchain_hash=f'0x{payment.id.hex}'
        )

        self.stdout.write(f'✓ USDC received and converted')
        self.stdout.write(f'  - Circle Transfer ID: {payment.circle_transfer_id}')
        self.stdout.write(f'  - Amount KES: {payment.amount_kes}')
        self.stdout.write(f'  - FX Rate: {payment.fx_rate}')
        self.stdout.write(f'  - Status: {payment.status}\n')

        return payment

    def complete_payout(self, payment):
        self.stdout.write(self.style.HTTP_INFO('Step 5: Completing M-PESA Payout'))

        payment = PaymentService.complete_payment(payment)

        self.stdout.write(f'✓ Payment completed')
        self.stdout.write(f'  - Yellow Card Payout ID: {payment.yellowcard_payout_id}')
        self.stdout.write(f'  - Status: {payment.status}')
        self.stdout.write(f'  - Completed At: {payment.completed_at}\n')

        return payment

    def show_summary(self, payment):
        self.stdout.write(self.style.HTTP_INFO('Payment Summary'))

        summary = PaymentService.get_payment_summary(payment)

        self.stdout.write(f'Payment ID: {summary["payment_id"]}')
        self.stdout.write(f'Status: {summary["status"]}')
        self.stdout.write(f'Amount USD: ${summary["amount_usd"]}')
        self.stdout.write(f'Amount KES: KES {summary["amount_kes"]}')
        self.stdout.write(f'Recipient: {summary["recipient"]["name"]} ({summary["recipient"]["phone"]})')

        if 'fees' in summary:
            fees = summary['fees']
            self.stdout.write('\nFee Breakdown:')
            self.stdout.write(f'  Withdrawal Fee: ${fees["withdrawal_fee_usd"]} (1.5%)')
            self.stdout.write(f'  FX Spread: ${fees["fx_spread_usd"]} (0.6%)')
            self.stdout.write(f'  Total Fees: ${fees["total_fees_usd"]}')
            self.stdout.write(f'  Net to Recipient: KES {fees["net_amount_kes"]}')

        # Check transactions
        self.stdout.write(f'\nTransactions:')
        for tx in payment.transactions.all():
            self.stdout.write(f'  - {tx.transaction_type}: {tx.amount} {tx.currency} ({tx.status})')