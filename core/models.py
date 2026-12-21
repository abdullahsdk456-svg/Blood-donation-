from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Donor(models.Model):
    BLOOD_GROUPS = [
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donor_profile',
    )

    name = models.CharField(max_length=100)

    phone = models.CharField(max_length=15)

    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS)
    city = models.CharField(max_length=100)

    is_available = models.BooleanField(default=True)
    last_donation_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def next_available_date(self):
        """Return the date the donor can donate again, or None if already eligible."""
        if not self.last_donation_date:
            return None
        eligible_date = self.last_donation_date + timedelta(
            days=settings.DONATION_COOLDOWN_DAYS
        )
        if timezone.localdate() < eligible_date:
            return eligible_date
        return None

    @property
    def is_restricted(self):
        """True if the donor is currently within the post-donation cooldown period."""
        return self.next_available_date is not None

    @property
    def restriction_start_date(self):
        """Return the donation date that started the active restriction, or None."""
        if self.is_restricted:
            return self.last_donation_date
        return None

    @property
    def remaining_restriction_days(self):
        """Return remaining cooldown days if restricted, otherwise 0."""
        if not self.next_available_date:
            return 0
        return max(0, (self.next_available_date - timezone.localdate()).days)

    @property
    def is_available_for_donation(self):
        """True when marked available and outside the cooldown period."""
        return self.is_available and self.next_available_date is None

    @classmethod
    def available_for_donation_qs(cls):
        """Return donors currently eligible to donate (available and past cooldown)."""
        cutoff_date = timezone.localdate() - timedelta(
            days=settings.DONATION_COOLDOWN_DAYS
        )
        return cls.objects.filter(is_available=True).filter(
            models.Q(last_donation_date__isnull=True)
            | models.Q(last_donation_date__lte=cutoff_date)
        )

    def __str__(self):
        return self.name


class BloodRequest(models.Model):

    BLOOD_GROUPS = [
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
    ]

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Fulfilled', 'Fulfilled'),
    ]

    URGENCY_CHOICES = [
        ('Normal', 'Normal'),
        ('Urgent', 'Urgent'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='blood_requests',
    )

    patient_name = models.CharField(max_length=100)

    contact_number = models.CharField(max_length=15)

    blood_group = models.CharField(
        max_length=3,
        choices=BLOOD_GROUPS
    )

    units_required = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )

    hospital_name = models.CharField(max_length=150)

    city = models.CharField(max_length=100)

    urgency = models.CharField(
        max_length=10,
        choices=URGENCY_CHOICES,
        default='Normal',
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.patient_name
