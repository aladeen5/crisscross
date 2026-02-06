PaymentHub - US to Kenya Payment Platform

Cross-border payment platform enabling US-based clients to send payments to Kenyan recipients via USDC stablecoin, with automatic conversion to KES and M-PESA payout.

 Features

- **USDC to KES Conversion**: Automatic conversion using real-time FX rates
- **M-PESA Integration**: Direct payout to Kenyan mobile money accounts
- **KYC Verification**: Secure identity verification via Sumsub
- **Fraud Detection**: AI-powered fraud monitoring and alerts
- **Withdrawal Limits**: Configurable daily/weekly/monthly limits
- **Fee Transparency**: 1.5% withdrawal fee + 0.6% FX spread
- **Admin Dashboard**: Comprehensive monitoring and management tools
- **Multi-tenant**: Support for freelancers, SMEs, and remote workers

##  Architecture

 Tech Stack

**Backend:**
- Django 5.2.8
- Django REST Framework
- PostgreSQL
- Python 3.12

**Frontend:**
- React 18
- Bootstrap 5
- Fetch API

**Integrations:**
- Circle API (USDC/Stablecoin)
- Yellow Card (Custody & M-PESA Off-ramp)
- Sumsub (KYC/AML)

### Project Structure

```
Psql_crm/
├── manage.py
├── Psql_crm/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── website/                    # Main Django app
│   ├── views.py               # Authentication & UI views
│   ├── urls.py
│   ├── models.py
│   └── templates/
├── payments/                   # Payment engine
│   ├── models.py              # Payment, Transaction, FeeRecord, etc.
│   ├── services.py            # Business logic layer
│   ├── integrations.py        # Partner API clients
│   ├── api_views.py           # REST API endpoints
│   ├── serializers.py         # DRF serializers
│   ├── admin.py               # Enhanced admin interface
│   └── management/
│       └── commands/          # CLI tools
└── payment-frontend/          # React app
    ├── src/
    │   ├── components/        # React components
    │   ├── services/          # API client
    │   └── App.js
    └── package.json
```

## Prerequisites

- Python 3.12+
- Node.js 16+
- PostgreSQL 14+
- Circle API account (testnet)
- Yellow Card partnership (pending)
- Sumsub API account (optional)

## Installation

### 1. Backend Setup

```bash
# Clone repository
cd ~/PycharmProjects/Psql_crm

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install django djangorestframework django-cors-headers python-decouple requests

# Create .env file
cat > .env << EOF
CIRCLE_API_KEY=your_circle_api_key_here
CIRCLE_USE_TESTNET=True
YELLOWCARD_API_KEY=your_key_here
SUMSUB_API_TOKEN=your_token_here
SUMSUB_API_SECRET=your_secret_here
USE_MOCK_INTEGRATIONS=True
EOF

# Run migrations
python manage.py makemigrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Create test user with verified KYC
python manage.py shell
```

```python
from django.contrib.auth.models import User
from payments.models import UserProfile, WithdrawalLimit, PartnerWallet

# Create test user
user = User.objects.create_user(
    username='testuser',
    email='test@example.com',
    password='testpass123'
)

# Setup profile
profile = UserProfile.objects.create(
    user=user,
    kyc_status='VERIFIED',
    primary_mpesa_number='+254712345678',
    mpesa_name='Test User'
)

# Create limits
WithdrawalLimit.objects.create(user=user)

# Create partner wallet
PartnerWallet.objects.create(
    partner='CIRCLE',
    wallet_address='0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb',
    currency='USDC',
    is_active=True
)
```

```bash
# Start Django server
python manage.py runserver
```

### 2. Frontend Setup

```bash
cd payment-frontend

# Install dependencies
npm install

# Create .env
echo "REACT_APP_API_URL=http://127.0.0.1:8000" > .env

# Start React app
npm start
```

### 3. Access the Application

- **Django Admin**: http://127.0.0.1:8000/admin
- **Django UI**: http://127.0.0.1:8000
- **React Frontend**: http://localhost:3000
- **API Documentation**: http://127.0.0.1:8000/api/

## 💳 Payment Flow

### Complete Transaction Lifecycle

```
1. US CLIENT (Payer)
   ↓ Sends $100 USDC to platform wallet
   
2. CIRCLE API (Detection)
   ↓ Webhook notifies platform of USDC receipt
   
3. PLATFORM (Processing)
   ↓ Validates transaction
   ↓ Applies fees: $100 - $2.10 (2.1%) = $97.90
   ↓ Converts to KES at current rate (129.50)
   ↓ Net amount: KES 12,678
   
4. YELLOW CARD (Conversion & Payout)
   ↓ Processes KES conversion
   ↓ Initiates M-PESA payout
   
5. KENYAN USER (Recipient)
   ✓ Receives KES 12,678 in M-PESA account
```

### Payment States

- `INITIATED` - Payment created, awaiting USDC
- `USDC_RECEIVED` - USDC received, starting conversion
- `CONVERSION_PENDING` - Converting USDC to KES
- `CONVERSION_COMPLETE` - KES ready, initiating payout
- `PAYOUT_PENDING` - M-PESA payout in progress
- `COMPLETED` - Payment successfully delivered
- `FAILED` - Payment failed (with reason)

## 🔒 Security Features

### Fraud Detection Rules

**Auto-block conditions:**
- Same amount repeated 3+ times in 2 hours
- 5+ different M-PESA numbers in 24 hours
- Withdrawal limits exceeded

**Manual review flags:**
- First withdrawal over $300
- Sudden increase in frequency
- Pattern of round numbers (100, 200, 500)

### Withdrawal Limits

- **Daily**: 3 withdrawals
- **Weekly**: 5 withdrawals
- **Monthly**: 10 withdrawals
- **Per Transaction**: $10 - $500 USD

### KYC Requirements

Users must complete KYC verification before receiving payments:
- Government-issued ID
- Proof of address
- Selfie verification
- Phone number verification

## Fee Structure

- **Withdrawal Fee**: 1.5% of transaction amount
- **FX Spread**: 0.6% on currency conversion
- **Total Fee**: 2.1% per transaction
- **Deposit Fee**: FREE
- **Monthly Fee**: FREE

**Example:**
- Send: $100.00 USD
- Fees: $2.10 (2.1%)
- Net: $97.90 USD
- Receive: ~KES 12,678 (at rate 129.50)

## Management Commands

### Test Integration APIs

```bash
# Test Circle API
python manage.py test_integrations

# Test complete payment flow
python manage.py test_payment_flow

# Check wallet balance
python manage.py check_balance 0xWalletAddress

# Test Circle API specifically
python manage.py test_circle_api
```

### Database Management

```bash
# Create database backup
python manage.py dumpdata > backup.json

# Reset database
python manage.py flush

# Load fixtures
python manage.py loaddata backup.json
```

## 📊 API Endpoints

### Authentication
- `POST /api/login/` - User login
- `POST /logout/` - User logout

### Payments
- `POST /api/payments/initiate/` - Create payment
- `GET /api/payments/` - List payments
- `GET /api/payments/<id>/` - Payment details
- `GET /api/payments/<id>/status/` - Quick status check
- `POST /api/payments/estimate-fees/` - Calculate fees

### User Management
- `GET /api/profile/` - Get user profile
- `PUT /api/profile/` - Update profile
- `GET /api/withdrawals/limits/` - Check limits
- `GET /api/dashboard/` - Dashboard summary

### Testing (Development Only)
- `POST /api/payments/<id>/simulate/` - Simulate payment flow

## Configuration

### Environment Variables

```bash
# Django
SECRET_KEY=your_secret_key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/dbname

# Circle API
CIRCLE_API_KEY=your_circle_api_key
CIRCLE_USE_TESTNET=True

# Yellow Card
YELLOWCARD_API_KEY=your_yellowcard_key
USE_MOCK_INTEGRATIONS=True

# Sumsub
SUMSUB_API_TOKEN=your_sumsub_token
SUMSUB_API_SECRET=your_sumsub_secret

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

### Django Settings

Key settings in `settings.py`:

```python
# CORS Configuration
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# Session Configuration
SESSION_COOKIE_SAMESITE = None
SESSION_COOKIE_SECURE = False  # True in production
CSRF_COOKIE_SAMESITE = None
CSRF_COOKIE_SECURE = False  # True in production

# Partner Integrations
USE_MOCK_INTEGRATIONS = True  # False in production
```

## User Guide

### For Recipients (Kenyan Users)

1. **Register Account**
   - Go to registration page
   - Create username and password
   - Verify email

2. **Complete Profile**
   - Add M-PESA number
   - Add M-PESA account name
   - Must match registered M-PESA account

3. **Complete KYC**
   - Upload government ID
   - Upload proof of address
   - Take selfie photo
   - Wait for verification (24-48 hours)

4. **Receive Payments**
   - Share your payment details with US clients
   - Monitor payments in dashboard
   - Receive KES directly to M-PESA

### For Senders (US Clients)

1. **Get Recipient Details**
   - Recipient's platform username or wallet address
   - Recipient's name (for verification)

2. **Send USDC**
   - Send USDC to platform wallet address
   - Include recipient reference in transaction
   - Minimum: $10, Maximum: $500

3. **Track Payment**
   - Payment processes automatically
   - Recipient receives KES in 5-10 minutes
   - Both parties receive confirmation

## Troubleshooting

### Common Issues

**React login not working:**
- Clear browser cookies
- Check CORS settings
- Verify Django session settings
- Login via Django admin first: http://127.0.0.1:8000/admin

**Payment fails:**
- Check withdrawal limits
- Verify KYC status
- Check M-PESA number format (+254...)
- Review fraud alerts in admin

**Circle API errors:**
- Verify API key is correct
- Check testnet vs production mode
- Ensure wallet has USDC balance
- Check Circle API status

### Debug Mode

Enable detailed logging:

```python
# settings.py
LOGGING = {
    'version': 1,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'payments': {
            'handlers': ['console'],
            'level': 'DEBUG',
        },
    },
}
```

## Deployment

### Production Checklist

- [ ] Set `DEBUG = False`
- [ ] Configure production database
- [ ] Set up HTTPS/SSL certificates
- [ ] Configure production CORS origins
- [ ] Set `SESSION_COOKIE_SECURE = True`
- [ ] Set `CSRF_COOKIE_SECURE = True`
- [ ] Use environment variables for secrets
- [ ] Set up Circle production API
- [ ] Enable Yellow Card production
- [ ] Configure Sumsub production
- [ ] Set up monitoring (Sentry, etc.)
- [ ] Configure backup strategy
- [ ] Set up logging aggregation
- [ ] Enable rate limiting
- [ ] Configure CDN for static files

### Recommended Stack

- **Hosting**: AWS, DigitalOcean, or Heroku
- **Database**: AWS RDS PostgreSQL
- **Static Files**: AWS S3 + CloudFront
- **Frontend**: Vercel or Netlify
- **Monitoring**: Sentry + Datadog
- **CI/CD**: GitHub Actions

## 📄 License

Proprietary - All Rights Reserved

## Team

- **Developer**: Your Name
- **Partners**: Circle, Yellow Card, Sumsub

## 📞 Support

- **Email**: support@paymenthub.com
- **Documentation**: https://docs.paymenthub.com
- **Status**: https://status.paymenthub.com

## Version History

### v1.0.0 (Current)
- Initial release
- Circle API integration (testnet)
- Mock Yellow Card integration
- Mock Sumsub integration
- Django admin dashboard
- React frontend
- Complete payment flow
- Fraud detection system
- Withdrawal limits
- Fee calculation

### Roadmap
- [ ] Circle production integration
- [ ] Yellow Card production integration
- [ ] Sumsub KYC SDK integration
- [ ] Webhook handlers for real-time updates
- [ ] Email notifications
- [ ] SMS notifications
- [ ] Multi-currency support (Uganda, Tanzania)
- [ ] Batch payments
- [ ] Payment scheduling
- [ ] Mobile app (iOS/Android)
- [ ] API for third-party integrations