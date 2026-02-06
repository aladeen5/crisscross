from rest_framework import status, generics, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.db.models import Q
from django.shortcuts import get_object_or_404
from .models import Payment, UserProfile, WithdrawalLimit, FraudAlert
from .serializers import (
    PaymentDetailSerializer, PaymentListSerializer, PaymentInitiateSerializer,
    UserProfileSerializer, WithdrawalLimitSerializer, FraudAlertSerializer,
    UpdateProfileSerializer
)
from .services import PaymentService, WithdrawalLimitService

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate, login


@api_view(['POST'])
@permission_classes([AllowAny])
def api_login(request):
    """API login endpoint that works with CORS"""
    username = request.data.get('username')
    password = request.data.get('password')

    if not username or not password:
        return Response(
            {'error': 'Please provide both username and password'},
            status=status.HTTP_400_BAD_REQUEST
        )

    user = authenticate(request, username=username, password=password)

    if user is not None:
        login(request, user)
        return Response({
            'success': True,
            'message': 'Login successful',
            'user': {
                'username': user.username,
                'email': user.email
            }
        })
    else:
        return Response(
            {'error': 'Invalid username or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )


class PaymentInitiateAPIView(APIView):
    """
    POST /api/payments/initiate/
    Initiate a new payment
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PaymentInitiateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {'error': 'Invalid data', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check if user profile is complete
        if not request.user.profile.primary_mpesa_number:
            return Response(
                {'error': 'Please complete your profile before making payments'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check KYC status
        if request.user.profile.kyc_status != 'VERIFIED':
            return Response(
                {'error': 'Please complete KYC verification before making payments'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            # Initiate payment
            payment = PaymentService.initiate_payment(
                user=request.user,
                amount_usd=serializer.validated_data['amount_usd'],
                recipient_phone=serializer.validated_data['recipient_phone'],
                recipient_name=serializer.validated_data['recipient_name']
            )

            # Return payment details
            response_serializer = PaymentDetailSerializer(payment)
            return Response(
                {
                    'message': 'Payment initiated successfully',
                    'payment': response_serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class PaymentDetailAPIView(APIView):
    """
    GET /api/payments/<payment_id>/
    Get payment details
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, payment_id):
        try:
            payment = Payment.objects.get(id=payment_id, user=request.user)
            serializer = PaymentDetailSerializer(payment)
            return Response(serializer.data)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class PaymentListAPIView(generics.ListAPIView):
    """
    GET /api/payments/
    List all user payments with optional filtering
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PaymentListSerializer

    def get_queryset(self):
        queryset = Payment.objects.filter(user=self.request.user).order_by('-created_at')

        # Filter by status
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        # Filter by date range
        start_date = self.request.query_params.get('start_date', None)
        end_date = self.request.query_params.get('end_date', None)

        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)

        return queryset


class WithdrawalLimitsAPIView(APIView):
    """
    GET /api/withdrawals/limits/
    Get user's withdrawal limits
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        limit, created = WithdrawalLimit.objects.get_or_create(user=request.user)
        serializer = WithdrawalLimitSerializer(limit)
        return Response(serializer.data)


class UserProfileAPIView(APIView):
    """
    GET /api/profile/
    Get user profile

    PUT /api/profile/
    Update user profile
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = request.user.profile
        serializer = UserProfileSerializer(profile)
        return Response(serializer.data)

    def put(self, request):
        serializer = UpdateProfileSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {'error': 'Invalid data', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Update profile
        profile = request.user.profile
        profile.primary_mpesa_number = serializer.validated_data['primary_mpesa_number']
        profile.mpesa_name = serializer.validated_data['mpesa_name']
        profile.save()

        response_serializer = UserProfileSerializer(profile)
        return Response(
            {
                'message': 'Profile updated successfully',
                'profile': response_serializer.data
            }
        )


class PaymentStatusAPIView(APIView):
    """
    GET /api/payments/<payment_id>/status/
    Quick status check for a payment
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, payment_id):
        try:
            payment = Payment.objects.get(id=payment_id, user=request.user)
            return Response({
                'payment_id': str(payment.id),
                'status': payment.status,
                'status_display': payment.get_status_display(),
                'status_message': payment.status_message,
                'amount_usd': payment.amount_usd,
                'amount_kes': payment.amount_kes,
                'created_at': payment.created_at,
                'completed_at': payment.completed_at,
                'is_completed': payment.is_completed(),
                'is_failed': payment.is_failed(),
            })
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class FeeEstimateAPIView(APIView):
    """
    POST /api/payments/estimate-fees/
    Calculate fees for a given amount
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        amount_usd = request.data.get('amount_usd')

        if not amount_usd:
            return Response(
                {'error': 'amount_usd is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            from decimal import Decimal
            from .services import FeeCalculationService, PaymentService

            amount_usd = Decimal(str(amount_usd))

            # Validate amount range
            if amount_usd < Decimal('10.00') or amount_usd > Decimal('500.00'):
                return Response(
                    {'error': 'Amount must be between $10.00 and $500.00'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Get current FX rate
            fx_rate = PaymentService._get_current_fx_rate()

            # Calculate fees
            fee_breakdown = FeeCalculationService.calculate_fees(amount_usd, fx_rate)

            return Response({
                'amount_usd': amount_usd,
                'fx_rate': fx_rate,
                'fees': {
                    'withdrawal_fee_percent': '1.5%',
                    'fx_spread_percent': '0.6%',
                    'withdrawal_fee_usd': fee_breakdown['withdrawal_fee_usd'],
                    'fx_spread_usd': fee_breakdown['fx_spread_usd'],
                    'total_fees_usd': fee_breakdown['total_fees_usd'],
                },
                'net_amounts': {
                    'net_amount_usd': fee_breakdown['net_amount_usd'],
                    'net_amount_kes': fee_breakdown['net_amount_kes'],
                    'effective_fx_rate': fee_breakdown['effective_fx_rate'],
                }
            })

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class FraudAlertsAPIView(generics.ListAPIView):
    """
    GET /api/fraud-alerts/
    List fraud alerts for user (staff only)
    """
    permission_classes = [permissions.IsAdminUser]
    serializer_class = FraudAlertSerializer

    def get_queryset(self):
        queryset = FraudAlert.objects.all().order_by('-created_at')

        # Filter by user
        user_id = self.request.query_params.get('user_id', None)
        if user_id:
            queryset = queryset.filter(user__id=user_id)

        # Filter by status
        alert_status = self.request.query_params.get('status', None)
        if alert_status:
            queryset = queryset.filter(status=alert_status)

        # Filter by severity
        severity = self.request.query_params.get('severity', None)
        if severity:
            queryset = queryset.filter(severity=severity)

        return queryset


# Testing endpoints (remove in production)
class SimulatePaymentFlowAPIView(APIView):
    """
    POST /api/payments/<payment_id>/simulate/
    TESTING ONLY: Simulate the complete payment flow
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, payment_id):
        try:
            payment = Payment.objects.get(id=payment_id, user=request.user)

            if payment.status == 'INITIATED':
                # Simulate USDC received
                payment = PaymentService.process_usdc_received(
                    payment,
                    circle_transfer_id=f"CIRCLE_{payment.id.hex[:12]}",
                    blockchain_hash=f"0x{payment.id.hex}"
                )

            if payment.status == 'PAYOUT_PENDING':
                # Simulate completion
                payment = PaymentService.complete_payment(payment)

            serializer = PaymentDetailSerializer(payment)
            return Response({
                'message': 'Payment flow simulated',
                'payment': serializer.data
            })

        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


# Summary endpoint for dashboard
@api_view(['GET'])
def dashboard_summary(request):
    """
    GET /api/dashboard/
    Get user dashboard summary
    """
    # Debug prints
    print(f"=== Dashboard Request Debug ===")
    print(f"User authenticated: {request.user.is_authenticated}")
    print(f"User: {request.user}")
    print(f"Session key: {request.session.session_key}")
    print(f"Cookies received: {request.COOKIES}")
    print(f"Headers: {request.headers}")
    print(f"================================")

    # Manual authentication check
    if not request.user.is_authenticated:
        return Response(
            {'error': 'Not authenticated. Please login first.'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    user = request.user

    # Get profile
    profile, created = UserProfile.objects.get_or_create(user=user)
    if created:
        WithdrawalLimit.objects.get_or_create(user=user)

    # Get limits
    can_withdraw, limit_info = WithdrawalLimitService.check_limits(user)

    # Get payment stats
    total_payments = Payment.objects.filter(user=user).count()
    completed_payments = Payment.objects.filter(user=user, status='COMPLETED').count()
    pending_payments = Payment.objects.filter(
        user=user,
        status__in=['INITIATED', 'USDC_RECEIVED', 'CONVERSION_PENDING', 'PAYOUT_PENDING']
    ).count()

    # Get recent payments
    recent_payments = Payment.objects.filter(user=user).order_by('-created_at')[:5]
    recent_serializer = PaymentListSerializer(recent_payments, many=True)

    return Response({
        'profile': {
            'kyc_status': profile.kyc_status,
            'is_verified': profile.is_verified(),
            'can_transact': profile.can_transact(),
            'primary_mpesa_number': profile.primary_mpesa_number,
        },
        'limits': limit_info,
        'stats': {
            'total_payments': total_payments,
            'completed_payments': completed_payments,
            'pending_payments': pending_payments,
        },
        'recent_payments': recent_serializer.data
    })