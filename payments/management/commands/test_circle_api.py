"""
Test Circle API connectivity
Usage: python manage.py test_circle_api
"""
from django.core.management.base import BaseCommand
from payments.integrations import get_circle_client
from django.conf import settings


class Command(BaseCommand):
    help = 'Test Circle API integration'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Testing Circle API Integration...\n'))

        # Check if API key is configured
        api_key = getattr(settings, 'CIRCLE_API_KEY', None)
        if not api_key:
            self.stdout.write(self.style.ERROR('❌ Circle API key not configured'))
            self.stdout.write('Please add CIRCLE_API_KEY to your settings.py or .env file')
            return

        self.stdout.write(f'✓ API Key configured: {api_key[:10]}...')

        # Test API connection
        circle = get_circle_client(use_testnet=True)

        try:
            # Test 1: Create a wallet
            self.stdout.write('\n1. Testing Wallet Creation...')
            wallet = circle.create_wallet('test_user_123')
            self.stdout.write(self.style.SUCCESS(f'✓ Wallet created successfully'))
            self.stdout.write(f'  - Wallet ID: {wallet["wallet_id"]}')
            self.stdout.write(f'  - Address: {wallet["address"]}')
            self.stdout.write(f'  - Chain: {wallet["chain"]}')
            self.stdout.write(f'  - Currency: {wallet["currency"]}')

            # Test 2: Check wallet balance
            self.stdout.write('\n2. Testing Balance Check...')
            balance = circle.get_wallet_balance(wallet["address"])
            self.stdout.write(self.style.SUCCESS(f'✓ Balance: {balance} USDC'))

            # Test 3: Monitor transfers
            self.stdout.write('\n3. Testing Transfer Monitoring...')
            transfers = circle.monitor_incoming_transfers(wallet["address"])
            self.stdout.write(self.style.SUCCESS(f'✓ Found {len(transfers)} transfers'))

            self.stdout.write(self.style.SUCCESS('\n✅ All Circle API tests passed!'))
            self.stdout.write('\nNext steps:')
            self.stdout.write('1. Get testnet USDC from Circle faucet')
            self.stdout.write('2. Send test transaction to your wallet')
            self.stdout.write('3. Monitor for incoming transfers')

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n❌ Circle API test failed: {str(e)}'))


"""
Circle Testnet Faucet:

Go to https://faucet.circle.com/
Connect your wallet or paste the wallet address from the test
Request testnet USDC
Wait a few minutes for it to arrive


Check your wallet balance:


python manage.py shell

from payments.integrations import get_circle_client

circle = get_circle_client(use_testnet=True)
balance = circle.get_wallet_balance('0x5e0dc526673d4e71afe916b3ddbcfed6669390ff')
print(f"Balance: {balance} USDC")
"""