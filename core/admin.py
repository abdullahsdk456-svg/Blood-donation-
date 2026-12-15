
from django.contrib import admin
from .models import Donor, BloodRequest


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'phone',
        'blood_group',
        'city',
        'is_available',
        'created_at',
    )

    list_filter = ('blood_group', 'city', 'is_available')

    search_fields = ('name', 'phone', 'city')


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):

    list_display = (
        'patient_name',
        'contact_number',
        'blood_group',
        'units_required',
        'hospital_name',
        'city',
        'status',
        'created_at',
    )

    list_filter = ('blood_group', 'city', 'status')

    search_fields = (
        'patient_name',
        'contact_number',
        'hospital_name',
        'city',
    )
