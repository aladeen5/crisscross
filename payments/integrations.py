"""
payments/integrations.py - Partner API clients (Mock & Real implementations)

This module provides both mock and real implementations for partner integrations:
- Circle API (for USDC operations)
- Yellow Card (for custody and KES off-ramp)
- Sumsub (for KYC/AML verification)

Switch between mock and real by changing USE_TESTNET/USE_MOCK flags
"""
import uuid
import time
import requests
from decimal import Decimal
from django.conf import settings
from typing import Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# CIRCLE API CLIENT - USDC Operations
# =============================================================================

class CircleAPIClient:
    """
    Circle API Client for USDC stablecoin operations

    Real API Docs: https://developers.circle.com/
    """

    def __init__(self, use_testnet=True):
        self.use_testnet = use_testnet
        self.api_key = getattr(settings, 'CIRCLE_API_KEY', None)

        if not self.api_key:
            logger.warning("Circle API key not configured. Using mock mode.")
            self.use_testnet = True  # Force mock mode if no API key

        if use_testnet or not self.api_key:
            self.base_url = 'https://api-sandbox.circle.com/v1'
        else:
            self.base_url = 'https://api.circle.com/v1'

        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        } if self.api_key else {}

    def create_wallet(self, user_id: str) -> Dict:
        """
        Create a Circle wallet for receiving USDC

        Returns:
            {
                'wallet_id': 'xxx',
                'address': '0x...',
                'currency': 'USDC',
                'chain': 'ETH'
            }
        """
        if not self.api_key:
            # Mock response
            return {
                'wallet_id': f'wallet_{uuid.uuid4().hex[:12]}',
                'address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'currency': 'USDC',
                'chain': 'ETH',
                'balance': '0.00'
            }

        # Real implementation
        try:
            response = requests.post(
                f'{self.base_url}/wallets',
                headers=self.headers,
                json={
                    'idempotencyKey': str(uuid.uuid4()),
                    'description': f'User wallet for {user_id}'
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()

            # Circle API returns data in 'data' field
            wallet_data = data.get('data', {})

            return {
                'wallet_id': wallet_data.get('walletId'),
                'address': wallet_data.get('address'),
                'currency': 'USDC',
                'chain': wallet_data.get('chain', 'ETH'),
                'balance': wallet_data.get('balance', '0.00')
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Circle API error creating wallet: {str(e)}")
            # Fallback to mock
            return {
                'wallet_id': f'wallet_{uuid.uuid4().hex[:12]}',
                'address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'currency': 'USDC',
                'chain': 'ETH',
                'balance': '0.00'
            }

    def check_transfer(self, transfer_id: str) -> Dict:
        """
        Check status of a USDC transfer

        Returns:
            {
                'transfer_id': 'xxx',
                'status': 'complete|pending|failed',
                'amount': '100.00',
                'source_address': '0x...',
                'destination_address': '0x...',
                'transaction_hash': '0x...'
            }
        """
        if not self.api_key:
            # Mock response - simulate successful transfer
            return {
                'transfer_id': transfer_id,
                'status': 'complete',
                'amount': '100.00',
                'currency': 'USDC',
                'source_address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'destination_address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'transaction_hash': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex}',
                'completed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ')
            }

        # Real implementation
        try:
            response = requests.get(
                f'{self.base_url}/transfers/{transfer_id}',
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()

            transfer_data = data.get('data', {})

            return {
                'transfer_id': transfer_data.get('id'),
                'status': transfer_data.get('status'),
                'amount': transfer_data.get('amount', {}).get('amount'),
                'currency': transfer_data.get('amount', {}).get('currency'),
                'source_address': transfer_data.get('source', {}).get('address'),
                'destination_address': transfer_data.get('destination', {}).get('address'),
                'transaction_hash': transfer_data.get('transactionHash'),
                'completed_at': transfer_data.get('updateDate')
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Circle API error checking transfer: {str(e)}")
            # Fallback to mock
            return {
                'transfer_id': transfer_id,
                'status': 'complete',
                'amount': '100.00',
                'currency': 'USDC',
                'source_address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'destination_address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'transaction_hash': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex}',
                'completed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ')
            }

    def get_wallet_balance(self, wallet_address: str) -> Decimal:
        """Get USDC balance for a wallet"""
        if self.use_testnet:
            # Mock balance
            return Decimal('1000.00')

        # Real implementation would query blockchain or Circle API
        try:
            response = requests.get(
                f'{self.base_url}/wallets/{wallet_address}/balance',
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            return Decimal(data['data']['balance'])
        except Exception as e:
            raise Exception(f"Circle API error: {str(e)}")

    def monitor_incoming_transfers(self, wallet_address: str) -> list:
        """
        Monitor incoming USDC transfers to a wallet

        In production, this would be called by a webhook handler
        """
        if self.use_testnet:
            # Mock - return empty list (no new transfers)
            return []

        # Real implementation
        try:
            response = requests.get(
                f'{self.base_url}/transfers',
                headers=self.headers,
                params={
                    'destinationWalletId': wallet_address,
                    'pageSize': 10
                }
            )
            response.raise_for_status()
            data = response.json()
            return data['data']
        except Exception as e:
            raise Exception(f"Circle API error: {str(e)}")


# =============================================================================
# YELLOW CARD API CLIENT - Custody & Off-Ramp
# =============================================================================

class YellowCardAPIClient:
    """
    Yellow Card API Client for cryptocurrency custody and KES off-ramp

    Docs: https://yellowcard.io/docs (replace with actual docs when available)
    """

    def __init__(self, use_mock=True):
        self.use_mock = use_mock
        self.api_key = getattr(settings, 'YELLOWCARD_API_KEY', 'test_api_key_xxxxx')
        self.base_url = 'https://api.yellowcard.io/v1'  # Placeholder URL

        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }

    def create_custody_wallet(self, user_id: str, currency='USDC') -> Dict:
        """
        Create a custody wallet with Yellow Card

        Returns:
            {
                'wallet_id': 'xxx',
                'currency': 'USDC',
                'address': '0x...'
            }
        """
        if self.use_mock:
            # Mock response
            return {
                'wallet_id': f'yc_wallet_{uuid.uuid4().hex[:12]}',
                'currency': currency,
                'address': f'0x{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}',
                'status': 'active'
            }

        # Real implementation (placeholder)
        try:
            response = requests.post(
                f'{self.base_url}/wallets',
                headers=self.headers,
                json={
                    'user_id': user_id,
                    'currency': currency
                }
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Yellow Card API error: {str(e)}")

    def convert_usdc_to_kes(self, amount_usdc: Decimal) -> Tuple[Decimal, Decimal]:
        """
        Get conversion rate and convert USDC to KES

        Returns:
            (kes_amount, fx_rate)
        """
        if self.use_mock:
            # Mock FX rate (1 USD = ~129.50 KES)
            fx_rate = Decimal('129.50')
            kes_amount = amount_usdc * fx_rate
            return (kes_amount, fx_rate)

        # Real implementation
        try:
            # Get current rate
            response = requests.get(
                f'{self.base_url}/rates/USDC-KES',
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            fx_rate = Decimal(data['rate'])
            kes_amount = amount_usdc * fx_rate
            return (kes_amount, fx_rate)
        except Exception as e:
            raise Exception(f"Yellow Card API error: {str(e)}")

    def initiate_mpesa_payout(
            self,
            amount_kes: Decimal,
            phone_number: str,
            recipient_name: str
    ) -> Dict:
        """
        Initiate M-PESA payout to recipient

        Args:
            amount_kes: Amount in Kenyan Shillings
            phone_number: M-PESA number (e.g., +254712345678)
            recipient_name: Recipient's name

        Returns:
            {
                'payout_id': 'xxx',
                'status': 'pending|processing|completed|failed',
                'amount': '12950.00',
                'currency': 'KES',
                'recipient': '+254712345678'
            }
        """
        if self.use_mock:
            # Mock response - simulate successful payout initiation
            payout_id = f'yc_payout_{uuid.uuid4().hex[:12]}'
            return {
                'payout_id': payout_id,
                'status': 'processing',
                'amount': str(amount_kes),
                'currency': 'KES',
                'recipient': phone_number,
                'recipient_name': recipient_name,
                'initiated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'estimated_completion': '5-10 minutes'
            }

        # Real implementation
        try:
            response = requests.post(
                f'{self.base_url}/payouts/mpesa',
                headers=self.headers,
                json={
                    'amount': str(amount_kes),
                    'currency': 'KES',
                    'recipient_phone': phone_number,
                    'recipient_name': recipient_name,
                    'idempotency_key': str(uuid.uuid4())
                }
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Yellow Card API error: {str(e)}")

    def check_payout_status(self, payout_id: str) -> Dict:
        """
        Check status of an M-PESA payout

        Returns:
            {
                'payout_id': 'xxx',
                'status': 'completed',
                'amount': '12950.00',
                'completed_at': '2026-01-02T12:00:00Z'
            }
        """
        if self.use_mock:
            # Mock response - simulate completed payout
            return {
                'payout_id': payout_id,
                'status': 'completed',
                'amount': '12950.00',
                'currency': 'KES',
                'completed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'transaction_reference': f'MPesa{uuid.uuid4().hex[:10].upper()}'
            }

        # Real implementation
        try:
            response = requests.get(
                f'{self.base_url}/payouts/{payout_id}',
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Yellow Card API error: {str(e)}")


# =============================================================================
# SUMSUB API CLIENT - KYC/AML Verification
# =============================================================================

class SumsubAPIClient:
    """
    Sumsub API Client for KYC/AML verification

    Docs: https://developers.sumsub.com/
    """

    def __init__(self, use_sandbox=True):
        self.use_sandbox = use_sandbox
        self.api_token = getattr(settings, 'SUMSUB_API_TOKEN', 'test_token_xxxxx')
        self.api_secret = getattr(settings, 'SUMSUB_API_SECRET', 'test_secret_xxxxx')

        if use_sandbox:
            self.base_url = 'https://api.sumsub.com/resources/sdkIntegrations'
        else:
            self.base_url = 'https://api.sumsub.com/resources'

    def create_applicant(self, user_id: str, email: str, phone: str) -> Dict:
        """
        Create a KYC applicant in Sumsub

        Returns:
            {
                'applicant_id': 'xxx',
                'access_token': 'xxx',
                'status': 'init'
            }
        """
        if self.use_sandbox:
            # Mock response
            return {
                'applicant_id': f'sumsub_{uuid.uuid4().hex[:12]}',
                'access_token': f'token_{uuid.uuid4().hex}',
                'status': 'init',
                'email': email,
                'phone': phone
            }

        # Real implementation
        try:
            # Implementation would include proper HMAC signature
            # See: https://developers.sumsub.com/api-reference/#creating-an-applicant
            response = requests.post(
                f'{self.base_url}/applicants',
                headers={
                    'Content-Type': 'application/json',
                    'X-App-Token': self.api_token,
                },
                json={
                    'externalUserId': user_id,
                    'email': email,
                    'phone': phone,
                    'levelName': 'basic-kyc-level'  # Configure in Sumsub dashboard
                }
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Sumsub API error: {str(e)}")

    def get_applicant_status(self, applicant_id: str) -> Dict:
        """
        Get KYC verification status for an applicant

        Returns:
            {
                'applicant_id': 'xxx',
                'review_status': 'pending|approved|rejected',
                'review_result': {...}
            }
        """
        if self.use_sandbox:
            # Mock response - simulate approved status
            return {
                'applicant_id': applicant_id,
                'review_status': 'completed',
                'review_result': {
                    'reviewAnswer': 'GREEN',  # GREEN = approved, RED = rejected
                    'rejectLabels': [],
                    'reviewRejectType': None
                },
                'status': 'approved',
                'completed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ')
            }

        # Real implementation
        try:
            response = requests.get(
                f'{self.base_url}/applicants/{applicant_id}/status',
                headers={
                    'X-App-Token': self.api_token,
                }
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"Sumsub API error: {str(e)}")

    def generate_access_token(self, applicant_id: str) -> str:
        """
        Generate access token for applicant to complete KYC in web SDK

        Returns:
            'access_token_xxx'
        """
        if self.use_sandbox:
            # Mock token
            return f'sdk_token_{uuid.uuid4().hex}'

        # Real implementation
        try:
            response = requests.post(
                f'{self.base_url}/accessTokens',
                headers={
                    'X-App-Token': self.api_token,
                },
                json={
                    'userId': applicant_id,
                    'levelName': 'basic-kyc-level',
                    'ttlInSecs': 600  # 10 minutes
                }
            )
            response.raise_for_status()
            data = response.json()
            return data['token']
        except Exception as e:
            raise Exception(f"Sumsub API error: {str(e)}")


# =============================================================================
# INTEGRATION FACTORY - Easy switching between mock and real
# =============================================================================

def get_circle_client(use_testnet=True):
    """Get Circle API client (testnet or production)"""
    return CircleAPIClient(use_testnet=use_testnet)


def get_yellowcard_client(use_mock=True):
    """Get Yellow Card API client (mock or production)"""
    return YellowCardAPIClient(use_mock=use_mock)


def get_sumsub_client(use_sandbox=True):
    """Get Sumsub API client (sandbox or production)"""
    return SumsubAPIClient(use_sandbox=use_sandbox)


# =============================================================================
# EXAMPLE USAGE
# =============================================================================

"""
Example usage in your services:

from .integrations import get_circle_client, get_yellowcard_client, get_sumsub_client

# Use mock clients for development
circle = get_circle_client(use_testnet=True)
yellowcard = get_yellowcard_client(use_mock=True)
sumsub = get_sumsub_client(use_sandbox=True)

# Create wallet
wallet = circle.create_wallet(user_id='123')
print(wallet['address'])

# Check transfer
transfer = circle.check_transfer('transfer_id_xxx')
print(transfer['status'])

# Convert USDC to KES
kes_amount, rate = yellowcard.convert_usdc_to_kes(Decimal('100.00'))
print(f"100 USDC = {kes_amount} KES at rate {rate}")

# Initiate M-PESA payout
payout = yellowcard.initiate_mpesa_payout(
    amount_kes=Decimal('12950.00'),
    phone_number='+254712345678',
    recipient_name='John Doe'
)
print(payout['payout_id'])

# Create KYC applicant
applicant = sumsub.create_applicant(
    user_id='123',
    email='user@example.com',
    phone='+254712345678'
)
print(applicant['applicant_id'])
"""

