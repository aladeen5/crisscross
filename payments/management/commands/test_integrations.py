"""
This is a test file and thus not part of the project.
payments/management/commands/test_integrations.py

Usage: python manage.py test_integrations
"""
from django.core.management.base import BaseCommand
from decimal import Decimal
from payments.integrations import (
    get_circle_client,
    get_yellowcard_client,
    get_sumsub_client
)


class Command(BaseCommand):
    help = 'Test all partner integration clients'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Testing Partner Integrations...\n'))

        # Test Circle API
        self.test_circle()

        # Test Yellow Card API
        self.test_yellowcard()

        # Test Sumsub API
        self.test_sumsub()

        self.stdout.write(self.style.SUCCESS('\n✅ All integration tests passed!'))

    def test_circle(self):
        self.stdout.write(self.style.HTTP_INFO('=== Testing Circle API ==='))

        circle = get_circle_client(use_testnet=True)

        # Test wallet creation
        wallet = circle.create_wallet('user123')
        self.stdout.write(f"✓ Wallet created: {wallet['address']}")
        self.stdout.write(f"  - Wallet ID: {wallet['wallet_id']}")
        self.stdout.write(f"  - Currency: {wallet['currency']}")
        self.stdout.write(f"  - Chain: {wallet['chain']}")

        # Test transfer check
        transfer = circle.check_transfer('test_transfer_123')
        self.stdout.write(f"✓ Transfer checked: {transfer['status']}")
        self.stdout.write(f"  - Amount: {transfer['amount']} {transfer['currency']}")
        self.stdout.write(f"  - TX Hash: {transfer['transaction_hash'][:20]}...")

        # Test balance check
        balance = circle.get_wallet_balance(wallet['address'])
        self.stdout.write(f"✓ Balance retrieved: {balance} USDC\n")

    def test_yellowcard(self):
        self.stdout.write(self.style.HTTP_INFO('=== Testing Yellow Card API ==='))

        yellowcard = get_yellowcard_client(use_mock=True)

        # Test custody wallet
        wallet = yellowcard.create_custody_wallet('user123')
        self.stdout.write(f"✓ Custody wallet created: {wallet['wallet_id']}")
        self.stdout.write(f"  - Currency: {wallet['currency']}")
        self.stdout.write(f"  - Status: {wallet['status']}")

        # Test conversion
        kes, rate = yellowcard.convert_usdc_to_kes(Decimal('100.00'))
        self.stdout.write(f"✓ Conversion: 100 USD = {kes} KES")
        self.stdout.write(f"  - FX Rate: 1 USD = {rate} KES")

        # Test M-PESA payout
        payout = yellowcard.initiate_mpesa_payout(
            Decimal('12950.00'),
            '+254712345678',
            'John Doe'
        )
        self.stdout.write(f"✓ M-PESA payout initiated: {payout['payout_id']}")
        self.stdout.write(f"  - Amount: {payout['amount']} {payout['currency']}")
        self.stdout.write(f"  - Recipient: {payout['recipient']}")
        self.stdout.write(f"  - Status: {payout['status']}")

        # Test payout status
        payout_status = yellowcard.check_payout_status(payout['payout_id'])
        self.stdout.write(f"✓ Payout status: {payout_status['status']}")
        if payout_status.get('transaction_reference'):
            self.stdout.write(f"  - M-PESA Ref: {payout_status['transaction_reference']}\n")

    def test_sumsub(self):
        self.stdout.write(self.style.HTTP_INFO('=== Testing Sumsub API ==='))

        sumsub = get_sumsub_client(use_sandbox=True)

        # Test applicant creation
        applicant = sumsub.create_applicant(
            'user123',
            'test@example.com',
            '+254712345678'
        )
        self.stdout.write(f"✓ KYC applicant created: {applicant['applicant_id']}")
        self.stdout.write(f"  - Email: {applicant['email']}")
        self.stdout.write(f"  - Phone: {applicant['phone']}")
        self.stdout.write(f"  - Status: {applicant['status']}")

        # Test status check
        status = sumsub.get_applicant_status(applicant['applicant_id'])
        self.stdout.write(f"✓ KYC status checked: {status['status']}")
        self.stdout.write(f"  - Review Status: {status['review_status']}")
        self.stdout.write(f"  - Review Answer: {status['review_result']['reviewAnswer']}")

        # Test access token generation
        token = sumsub.generate_access_token(applicant['applicant_id'])
        self.stdout.write(f"✓ Access token generated: {token[:30]}...")
        self.stdout.write(f"  - Token length: {len(token)} characters\n")