# this is for making a testuser using django shell and thus is not part of the project.
from django.contrib.auth.models import User
from payments.models import UserProfile, WithdrawalLimit, PartnerWallet

# Create test user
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
    print("✓ Test user created")

# Set up profile with verified KYC
profile, _ = UserProfile.objects.get_or_create(user=user)
profile.kyc_status = 'VERIFIED'  # This is the key!
profile.primary_mpesa_number = '+254712345678'
profile.mpesa_name = 'Test User'
profile.save()
print(f"✓ Profile verified: KYC={profile.kyc_status}")

# Create withdrawal limits
limit, _ = WithdrawalLimit.objects.get_or_create(user=user)
print(f"✓ Limits: {limit.daily_count}/3 daily, {limit.weekly_count}/5 weekly, {limit.monthly_count}/10 monthly")

# Create partner wallet if it doesn't exist
wallet, created = PartnerWallet.objects.get_or_create(
    partner='CIRCLE',
    currency='USDC',
    defaults={
        'wallet_address': '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb',
        'is_active': True
    }
)
if created:
    print("✓ Partner wallet created")

print("\n✅ Setup complete!")
print(f"Login credentials:")
print(f"  Username: testuser")
print(f"  Password: testpass123")


"""
Now Login and Test:

Logout from admin in the Django app (http://127.0.0.1:8000)
Login as testuser:

Go to http://127.0.0.1:8000
Username: testuser
Password: testpass123


Go back to React app (http://localhost:3000) and refresh
You should now see:

✅ KYC Status: VERIFIED
✅ Can Transact: Yes
✅ "Send Money Now" button enabled
All withdrawal limits available (3/3, 5/5, 10/10)

Test the Complete Payment Flow:

Click "Send Money"
Fill the form:

Amount: 100.00
Recipient Name: Jane Doe
Recipient Phone: +254798765432


Click "Send Payment"
View the payment in the dashboard

Simulate the Payment Completion:
After creating a payment, run this to complete it:
python manage.py shell
"""

from payments.models import Payment
from payments.services import PaymentService

# Get the most recent payment
payment = Payment.objects.latest('created_at')
print(f"Payment: {payment.id} - Status: {payment.status}")

# Simulate USDC received
if payment.status == 'INITIATED':
    payment = PaymentService.process_usdc_received(
        payment,
        circle_transfer_id=f"CIRCLE_{payment.id.hex[:12]}",
        blockchain_hash=f"0x{payment.id.hex}"
    )
    print(f"✓ USDC received - Status: {payment.status}")

# Complete payout
if payment.status == 'PAYOUT_PENDING':
    payment = PaymentService.complete_payment(payment)
    print(f"✓ Payment completed - Status: {payment.status}")

# Show summary
summary = PaymentService.get_payment_summary(payment)
print(f"\n✅ Final Status: {summary['status']}")
print(f"Amount: ${summary['amount_usd']} → KES {summary['amount_kes']}")


"""
Or use the management command we created earlier:
python manage.py test_payment_flow

This will automatically:

Create a payment
Simulate USDC receipt
Convert to KES
Complete M-PESA payout
Show full summary

Expected Result:
After running the simulation, refresh your React dashboard and you should see:
Payment status: COMPLETED ✓
Payment appears in Recent Payments table
Withdrawal limits decreased by 1
"""