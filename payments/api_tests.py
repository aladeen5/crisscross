### Run in shell
# python manage.py shell
# Then paste the below

from payments.integrations import *
from decimal import Decimal

# Test Circle
print("=== Testing Circle API ===")
circle = get_circle_client(use_testnet=True)
wallet = circle.create_wallet('user123')
print(f"✓ Wallet created: {wallet['address']}")

transfer = circle.check_transfer('test_transfer_123')
print(f"✓ Transfer status: {transfer['status']}")

# Test Yellow Card
print("\n=== Testing Yellow Card API ===")
yellowcard = get_yellowcard_client(use_mock=True)
kes, rate = yellowcard.convert_usdc_to_kes(Decimal('100.00'))
print(f"✓ 100 USD = {kes} KES at rate {rate}")

payout = yellowcard.initiate_mpesa_payout(
    Decimal('12950.00'),
    '+254712345678',
    'John Doe'
)
print(f"✓ Payout initiated: {payout['payout_id']}")

payout_status = yellowcard.check_payout_status(payout['payout_id'])
print(f"✓ Payout status: {payout_status['status']}")

# Test Sumsub
print("\n=== Testing Sumsub API ===")
sumsub = get_sumsub_client(use_sandbox=True)
applicant = sumsub.create_applicant('user123', 'test@example.com', '+254712345678')
print(f"✓ Applicant created: {applicant['applicant_id']}")

status = sumsub.get_applicant_status(applicant['applicant_id'])
print(f"✓ KYC Status: {status['status']}")

token = sumsub.generate_access_token(applicant['applicant_id'])
print(f"✓ Access token: {token[:20]}...")

print("\n✅ All integration tests passed!")