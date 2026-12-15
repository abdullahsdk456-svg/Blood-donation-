from django.urls import path
from django.contrib.auth import views as auth_views

from . import views


urlpatterns = [

    # Main pages
    path('', views.home, name='home'),

    path(
        'donor-register/',
        views.donor_register,
        name='donor_register'
    ),

    path(
        'find-donors/',
        views.find_donors,
        name='find_donors'
    ),

    path(
        'blood-request/',
        views.blood_request,
        name='blood_request'
    ),

    path(
        'contact/',
        views.contact,
        name='contact'
    ),

    # User Authentication
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='core/login.html',
            redirect_authenticated_user=True,
        ),
        name='login'
    ),

    path(
        'logout/',
        auth_views.LogoutView.as_view(),
        name='logout'
    ),

    path(
        'signup/',
        views.signup,
        name='signup'
    ),

]