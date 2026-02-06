from django.core.management.base import BaseCommand
from payments.integrations import get_circle_client


class Command(BaseCommand):
    help = 'Check Circle wallet balance'

    def add_arguments(self, parser):
        parser.add_argument('wallet_address', type=str, help='Wallet address to check')

    def handle(self, *args, **options):
        wallet_address = options['wallet_address']
        circle = get_circle_client(use_testnet=True)

        try:
            balance = circle.get_wallet_balance(wallet_address)
            self.stdout.write(self.style.SUCCESS(f'Balance: {balance} USDC'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))



