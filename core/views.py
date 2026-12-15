from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

from .forms import BloodRequestForm, DonorForm
from .models import Donor


@login_required(login_url='login')
def home(request):
    return render(request, 'core/index.html')


@login_required(login_url='login')
def donor_register(request):
    if request.method == 'POST':
        form = DonorForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Registration successful! Your donor information has been saved.',
            )
            return redirect('donor_register')

    else:
        form = DonorForm()

    return render(request, 'core/donor_register.html', {'form': form})


@login_required(login_url='login')
def find_donors(request):
    donors_qs = Donor.objects.filter(is_available=True).order_by('-created_at', '-id')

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
            form.save()
            messages.success(
                request,
                'Request submitted successfully! Your blood request has been saved for review.',
            )
            return redirect('blood_request')

    else:
        form = BloodRequestForm()

    return render(
        request,
        'core/blood_request.html',
        {'form': form},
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