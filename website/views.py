"""
website/views.py - Updated with payment integration
"""
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from decimal import Decimal
from payments.models import WithdrawalLimit
from .forms import SignUpForm, AddRecordForm
from .models import Record
# Import payment services
from payments.models import Payment, UserProfile
from payments.services import PaymentService, WithdrawalLimitService


def home(request):
    """Home page with login and payment dashboard"""
    # If user is logged in, show their payments
    if request.user.is_authenticated:
        # Ensure user profile exists (safety check)
        user_profile, created = UserProfile.objects.get_or_create(user=request.user)
        if created:
            # Also create withdrawal limit if profile was just created
            WithdrawalLimit.objects.get_or_create(user=request.user)

        # Get user's recent payments
        recent_payments = Payment.objects.filter(user=request.user).order_by('-created_at')[:5]

        # Get withdrawal limits
        can_withdraw, limit_info = WithdrawalLimitService.check_limits(request.user)

        context = {
            'records': Record.objects.all(),
            'recent_payments': recent_payments,
            'limit_info': limit_info,
            'user_profile': user_profile,
        }
        return render(request, 'website/home.html', context)

    # If not logged in, handle login
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        # Authenticate
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, 'You have successfully logged in!')
            return redirect('home')
        else:
            messages.error(request, 'Username or password is incorrect!')
            return redirect('home')
    else:
        records = Record.objects.all()
        return render(request, 'website/home.html', {'records': records})


def about(request):
    return render(request, 'website/about.html')


def logout_user(request):
    logout(request)
    messages.success(request, 'You have successfully logged out!')
    return redirect('home')


def register_user(request):
    """User registration - UserProfile is auto-created via signal"""
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Ensure profile and limits are created (even if signal fails)
            UserProfile.objects.get_or_create(user=user)
            WithdrawalLimit.objects.get_or_create(user=user)

            # Authenticate and login
            username = form.cleaned_data['username']
            password = form.cleaned_data['password1']
            user = authenticate(request, username=username, password=password)
            login(request, user)
            messages.success(request, 'You have successfully registered! Please complete your profile.')
            return redirect('profile_setup')  # Redirect to profile setup
    else:
        form = SignUpForm()
        return render(request, 'website/register.html', {'form': form})

    return render(request, 'website/register.html', {'form': form})


@login_required
def profile_setup(request):
    """Setup user profile with M-PESA details"""
    user_profile = request.user.profile

    if request.method == 'POST':
        # Update profile with M-PESA details
        user_profile.primary_mpesa_number = request.POST.get('mpesa_number')
        user_profile.mpesa_name = request.POST.get('mpesa_name')
        user_profile.save()

        messages.success(request, 'Profile updated successfully!')
        return redirect('home')

    return render(request, 'website/profile_setup.html', {'profile': user_profile})


@login_required
def initiate_payment(request):
    """Initiate a new payment"""
    # Check if user profile is complete
    if not request.user.profile.primary_mpesa_number:
        messages.error(request, 'Please complete your profile before making payments.')
        return redirect('profile_setup')

    # Check KYC status
    if request.user.profile.kyc_status != 'VERIFIED':
        messages.warning(request, 'Please complete KYC verification before making payments.')
        return redirect('kyc_verification')

    if request.method == 'POST':
        try:
            # Convert amount to Decimal to avoid comparison issues
            amount_usd = Decimal(str(request.POST.get('amount_usd')))
            recipient_phone = request.POST.get('recipient_phone')
            recipient_name = request.POST.get('recipient_name')

            # Validate amount range
            if amount_usd < Decimal('10.00') or amount_usd > Decimal('500.00'):
                messages.error(request, 'Amount must be between $10.00 and $500.00')
                return redirect('initiate_payment')

            # Initiate payment through service
            payment = PaymentService.initiate_payment(
                user=request.user,
                amount_usd=amount_usd,
                recipient_phone=recipient_phone,
                recipient_name=recipient_name
            )

            messages.success(request, f'Payment initiated! ID: {payment.id}')
            return redirect('payment_detail', payment_id=payment.id)

        except Exception as e:
            messages.error(request, str(e))
            return redirect('initiate_payment')

    # Get withdrawal limits for display
    can_withdraw, limit_info = WithdrawalLimitService.check_limits(request.user)

    context = {
        'can_withdraw': can_withdraw,
        'limit_info': limit_info,
    }
    return render(request, 'website/initiate_payment.html', context)


@login_required
def payment_detail(request, payment_id):
    """View payment details"""
    try:
        payment = Payment.objects.get(id=payment_id, user=request.user)
        summary = PaymentService.get_payment_summary(payment)

        context = {
            'payment': payment,
            'summary': summary,
        }
        return render(request, 'website/payment_detail.html', context)
    except Payment.DoesNotExist:
        messages.error(request, 'Payment not found.')
        return redirect('home')


@login_required
def payment_history(request):
    """View all payments"""
    payments = Payment.objects.filter(user=request.user).order_by('-created_at')

    context = {
        'payments': payments,
    }
    return render(request, 'website/payment_history.html', context)


@login_required
def kyc_verification(request):
    """KYC verification page - integrate with Sumsub later"""
    user_profile = request.user.profile

    context = {
        'profile': user_profile,
    }
    return render(request, 'website/kyc_verification.html', context)


# FOR TESTING ONLY - Simulate payment flow
@login_required
def simulate_payment_flow(request, payment_id):
    """
    TESTING ONLY: Simulate the entire payment flow
    Remove this in production
    """
    try:
        payment = Payment.objects.get(id=payment_id, user=request.user)

        if payment.status == 'INITIATED':
            # Simulate USDC received
            payment = PaymentService.process_usdc_received(
                payment,
                circle_transfer_id=f"CIRCLE_{payment.id.hex[:12]}",
                blockchain_hash=f"0x{payment.id.hex}"
            )
            messages.info(request, 'Step 1: USDC received')

        # The service automatically progresses through:
        # USDC_RECEIVED -> convert_to_kes -> CONVERSION_COMPLETE -> payout_to_mpesa -> PAYOUT_PENDING

        if payment.status == 'PAYOUT_PENDING':
            # Simulate Yellow Card confirmation
            payment = PaymentService.complete_payment(payment)
            messages.success(request, 'Step 2: Payment completed!')

        return redirect('payment_detail', payment_id=payment.id)

    except Exception as e:
        messages.error(request, str(e))
        return redirect('home')

def customer_record(request, pk):
    if request.user.is_authenticated:
        customer_record = Record.objects.get(id=pk)
        return render(request, 'website/record.html', {'customer_record': customer_record})
    else:
        messages.error(request, 'You must be logged in to view this page!')
        return redirect('home')


def delete_record(request, pk):
    if request.user.is_authenticated:
        delete_it=Record.objects.get(id=pk)
        delete_it.delete()
        messages.success(request, 'You have successfully deleted the record!')
        return redirect('home')
    else:
        messages.error(request, 'You must be logged in to view this page!')
        return redirect('home')


def add_record(request):
    form = AddRecordForm(request.POST or None)
    if request.user.is_authenticated:
        if request.method == 'POST':
            if form.is_valid():
                add_record = form.save()
                messages.success(request, 'You have successfully added the record!')
                return redirect('home')
        return render(request, 'website/add_record.html', {'form': form})
    else:
        messages.error(request, 'You must be logged in to view this page!')
        return redirect('home')



def update_record(request, pk):
    if request.user.is_authenticated:
        current_record = Record.objects.get(id=pk)
        form = AddRecordForm(request.POST or None, instance=current_record)
        if form.is_valid():
            form.save()
            messages.success(request, 'You have successfully updated the record!')
            return redirect('home')
        return render(request, 'website/update_record.html', {'form': form})
    else:
        messages.error(request, 'You must be logged in to view this page!')
        return redirect('home')

