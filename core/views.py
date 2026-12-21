from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import BloodRequestForm, DonorForm, DonorProfileForm
from .models import BloodRequest, Donor


@login_required(login_url='login')
def home(request):
    return render(request, 'core/index.html')


@login_required(login_url='login')
def donor_register(request):
    existing_donor = Donor.objects.filter(user=request.user).first()
    if existing_donor:
        messages.info(
            request,
            'You are already registered as a donor. You can update your details below.',
        )
        return redirect('my_profile')

    if request.method == 'POST':
        form = DonorForm(request.POST)

        if form.is_valid():
            donor = form.save(commit=False)
            donor.user = request.user
            donor.save()
            messages.success(
                request,
                'Registration successful! Your donor profile is now linked to your account.',
            )
            return redirect('my_profile')

    else:
        form = DonorForm()

    return render(request, 'core/donor_register.html', {'form': form})


@login_required(login_url='login')
def my_profile(request):
    donor = Donor.objects.filter(user=request.user).first()
    form = None

    if donor:
        if request.method == 'POST':
            form = DonorProfileForm(request.POST, instance=donor)
            if form.is_valid():
                form.save()
                messages.success(request, 'Your donor profile has been updated.')
                return redirect('my_profile')
        else:
            form = DonorProfileForm(instance=donor)

    return render(
        request,
        'core/my_profile.html',
        {
            'donor': donor,
            'form': form,
            'cooldown_days': settings.DONATION_COOLDOWN_DAYS,
        },
    )


@login_required(login_url='login')
@require_POST
def mark_donated(request):
    donor = get_object_or_404(Donor, user=request.user)
    if donor.is_restricted:
        messages.info(
            request,
            f'You are currently restricted from donating blood. '
            f'Your next eligible donation date is: {donor.next_available_date}.',
        )
        return redirect('my_profile')

    donor.last_donation_date = timezone.localdate()
    donor.save(update_fields=['last_donation_date'])

    messages.success(
        request,
        f'Thank you! Your donation date ({donor.last_donation_date}) has been saved. '
        f'Your next eligible donation date is: {donor.next_available_date}.',
    )
    return redirect('my_profile')


def find_donors(request):
    donors_qs = Donor.available_for_donation_qs().order_by('-created_at', '-id')

    valid_blood_groups = {code for code, _ in Donor.BLOOD_GROUPS}
    blood_group = (request.GET.get('blood_group') or '').strip()
    city = (request.GET.get('city') or '').strip()

    if blood_group in valid_blood_groups:
        donors_qs = donors_qs.filter(blood_group=blood_group)
    else:
        blood_group = ''

    if city:
        donors_qs = donors_qs.filter(city__icontains=city)

    paginator = Paginator(donors_qs, 12)
    donors = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'core/find_donors.html',
        {
            'donors': donors,
            'blood_group': blood_group,
            'city': city,
        },
    )


@login_required(login_url='login')
def blood_request(request):
    if request.method == 'POST':
        form = BloodRequestForm(request.POST)

        if form.is_valid():
            saved_request = form.save(commit=False)
            saved_request.user = request.user
            saved_request.save()
            submitted_ids = list(request.session.get('submitted_request_ids', []))
            if saved_request.pk not in submitted_ids:
                submitted_ids.append(saved_request.pk)
            request.session['submitted_request_ids'] = submitted_ids

            messages.success(
                request,
                'Request submitted successfully! Matching eligible donors are listed below.',
            )
            return redirect('blood_request_detail', pk=saved_request.pk)

    else:
        form = BloodRequestForm()

    return render(
        request,
        'core/blood_request.html',
        {'form': form},
    )


@login_required(login_url='login')
def my_requests(request):
    requests_qs = BloodRequest.objects.filter(user=request.user).order_by('-created_at', '-id')
    return render(
        request,
        'core/my_requests.html',
        {'blood_requests': requests_qs},
    )


@login_required(login_url='login')
def blood_request_detail(request, pk):
    blood_req = get_object_or_404(BloodRequest, pk=pk)
    submitted_ids = request.session.get('submitted_request_ids', [])
    is_owner = blood_req.user_id == request.user.id or pk in submitted_ids
    if not request.user.is_staff and not is_owner:
        return HttpResponseForbidden('You are not authorized to view this blood request.')

    matching_donors = (
        Donor.available_for_donation_qs()
        .filter(blood_group=blood_req.blood_group)
        .order_by('-created_at', '-id')
    )

    return render(
        request,
        'core/blood_request_detail.html',
        {
            'blood_req': blood_req,
            'matching_donors': matching_donors,
        },
    )


def contact(request):
    return render(request, 'core/contact.html')


# USER SIGNUP
def signup(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()

            login(request, user)

            return redirect('home')

    else:
        form = UserCreationForm()

    return render(
        request,
        'core/signup.html',
        {'form': form}
    )