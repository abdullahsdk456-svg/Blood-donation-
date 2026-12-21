import re

from django import forms
from django.core.exceptions import ValidationError

from .models import BloodRequest, Donor


PAKISTANI_PHONE_RE = re.compile(r'^(?:\+92|0)(?:3\d{9}|[1-9]\d{8,9})$')


def normalize_phone_for_comparison(value):
    """Strip separators and normalize leading 0 to +92 for duplicate checks."""
    cleaned = re.sub(r'[\s\-]+', '', (value or '').strip())
    if cleaned.startswith('0') and len(cleaned) > 1:
        return '+92' + cleaned[1:]
    return cleaned


def validate_and_normalize_phone(value):
    """Validate Pakistani mobile/landline phone formats and normalize to +92."""
    cleaned = re.sub(r'[\s\-]+', '', (value or '').strip())
    if not PAKISTANI_PHONE_RE.match(cleaned):
        raise ValidationError(
            'Enter a valid Pakistani phone number (e.g., 03001234567 or +923001234567).'
        )
    if cleaned.startswith('0'):
        return '+92' + cleaned[1:]
    return cleaned


def clean_required_text(value, field_label):
    """Reject empty or whitespace-only text values."""
    cleaned = (value or '').strip()
    if not cleaned:
        raise ValidationError(f'{field_label} cannot be empty or whitespace only.')
    return cleaned


def validate_unique_donor_phone(value, exclude_pk=None):
    """Validate, normalize, and check uniqueness for a donor phone number."""
    normalized = validate_and_normalize_phone(value)
    existing_qs = Donor.objects.all()
    if exclude_pk is not None:
        existing_qs = existing_qs.exclude(pk=exclude_pk)
    for existing_phone in existing_qs.values_list('phone', flat=True):
        if normalize_phone_for_comparison(existing_phone) == normalized:
            raise ValidationError('A donor with this phone number is already registered.')
    return normalized


class DonorForm(forms.ModelForm):

    class Meta:
        model = Donor
        fields = [
            'name',
            'phone',
            'blood_group',
            'city',
        ]
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': '03001234567 or +923001234567'}),
        }

    def clean_name(self):
        return clean_required_text(self.cleaned_data.get('name'), 'Name')

    def clean_city(self):
        return clean_required_text(self.cleaned_data.get('city'), 'City')

    def clean_phone(self):
        exclude_pk = self.instance.pk if self.instance and self.instance.pk else None
        return validate_unique_donor_phone(self.cleaned_data.get('phone'), exclude_pk=exclude_pk)


class DonorProfileForm(forms.ModelForm):

    class Meta:
        model = Donor
        fields = [
            'phone',
            'city',
            'is_available',
        ]
        labels = {
            'is_available': 'Available for donation',
        }
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': '03001234567 or +923001234567'}),
        }

    def clean_city(self):
        return clean_required_text(self.cleaned_data.get('city'), 'City')

    def clean_phone(self):
        exclude_pk = self.instance.pk if self.instance and self.instance.pk else None
        return validate_unique_donor_phone(self.cleaned_data.get('phone'), exclude_pk=exclude_pk)


class BloodRequestForm(forms.ModelForm):

    class Meta:
        model = BloodRequest
        fields = [
            'patient_name',
            'contact_number',
            'blood_group',
            'units_required',
            'hospital_name',
            'city',
            'urgency',
        ]
        widgets = {
            'contact_number': forms.TextInput(attrs={'placeholder': '03001234567 or +923001234567'}),
            'units_required': forms.NumberInput(attrs={'min': 1, 'max': 20}),
        }

    def clean_patient_name(self):
        return clean_required_text(self.cleaned_data.get('patient_name'), 'Patient name')

    def clean_contact_number(self):
        return validate_and_normalize_phone(self.cleaned_data.get('contact_number'))

    def clean_hospital_name(self):
        return clean_required_text(self.cleaned_data.get('hospital_name'), 'Hospital name')

    def clean_city(self):
        return clean_required_text(self.cleaned_data.get('city'), 'City')

    def clean_units_required(self):
        units = self.cleaned_data.get('units_required')
        if units is None or units < 1 or units > 20:
            raise ValidationError('Units required must be between 1 and 20.')
        return units