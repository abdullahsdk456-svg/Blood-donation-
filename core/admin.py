
from django.contrib import admin
from django.utils import timezone

from .models import BloodRequest, Donor


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'blood_group',
        'city',
        'phone',
        'last_donation_date',
        'is_available',
        'eligibility_status',
    )

    list_filter = ('blood_group', 'city', 'is_available')

    search_fields = ('name', 'phone', 'city', 'blood_group')

    actions = ['mark_donated_today']

    @admin.display(boolean=True, description='Eligible Now')
    def eligibility_status(self, obj):
        return obj.is_available_for_donation

    @admin.action(description='Record donation today')
    def mark_donated_today(self, request, queryset):
        today = timezone.localdate()
        updated = queryset.update(last_donation_date=today)
        self.message_user(
            request,
            f'Recorded donation date ({today}) for {updated} donor(s).',
        )


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):

    list_display = (
        'patient_name',
        'hospital_name',
        'blood_group',
        'units_required',
        'urgency',
        'status',
    )

    list_filter = ('status', 'urgency', 'blood_group')

    search_fields = (
        'patient_name',
        'contact_number',
        'hospital_name',
        'city',
    )

    actions = ['mark_approved', 'mark_rejected', 'mark_fulfilled']

    @admin.action(description='Approve selected requests')
    def mark_approved(self, request, queryset):
        updated = queryset.update(status='Approved')
        self.message_user(request, f'Marked {updated} request(s) as Approved.')

    @admin.action(description='Reject selected requests')
    def mark_rejected(self, request, queryset):
        updated = queryset.update(status='Rejected')
        self.message_user(request, f'Marked {updated} request(s) as Rejected.')

    @admin.action(description='Mark selected requests as Fulfilled')
    def mark_fulfilled(self, request, queryset):
        updated = queryset.update(status='Fulfilled')
        self.message_user(request, f'Marked {updated} request(s) as Fulfilled.')
