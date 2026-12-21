from datetime import timedelta

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .admin import BloodRequestAdmin, DonorAdmin
from .models import BloodRequest, Donor

User = get_user_model()


class BloodLifeFeatureTests(TestCase):

    def setUp(self):
        self.user1 = User.objects.create_user(username='ali', password='StrongPassword123!')
        self.user2 = User.objects.create_user(username='sara', password='StrongPassword123!')
        self.staff = User.objects.create_superuser(
            username='admin_user',
            email='admin@example.com',
            password='AdminPassword123!',
        )
        self.rf = RequestFactory()

    def test_cooldown_constant_and_model_helpers(self):
        self.assertEqual(settings.DONATION_COOLDOWN_DAYS, 90)
        today = timezone.localdate()

        legacy_donor = Donor.objects.create(
            name='Legacy Donor',
            phone='+923001111111',
            blood_group='O+',
            city='Lahore',
            is_available=True,
        )
        self.assertIsNone(legacy_donor.user)
        self.assertIsNone(legacy_donor.last_donation_date)
        self.assertTrue(legacy_donor.is_available_for_donation)
        self.assertIsNone(legacy_donor.next_available_date)

        # 89 days ago -> still on cooldown
        donor_89 = Donor.objects.create(
            name='Donor 89',
            phone='+923002222222',
            blood_group='O+',
            city='Lahore',
            last_donation_date=today - timedelta(days=89),
        )
        self.assertFalse(donor_89.is_available_for_donation)
        self.assertEqual(donor_89.next_available_date, today + timedelta(days=1))
        self.assertEqual(donor_89.remaining_restriction_days, 1)
        self.assertEqual(donor_89.restriction_start_date, today - timedelta(days=89))

        # 90 days ago -> eligible again
        donor_90 = Donor.objects.create(
            name='Donor 90',
            phone='+923003333333',
            blood_group='O+',
            city='Lahore',
            last_donation_date=today - timedelta(days=90),
        )
        self.assertTrue(donor_90.is_available_for_donation)
        self.assertIsNone(donor_90.next_available_date)
        self.assertEqual(donor_90.remaining_restriction_days, 0)
        self.assertIsNone(donor_90.restriction_start_date)

        # Unavailable flag overrides cooldown
        donor_unavail = Donor.objects.create(
            name='Unavailable Donor',
            phone='+923004444444',
            blood_group='O+',
            city='Lahore',
            is_available=False,
        )
        self.assertFalse(donor_unavail.is_available_for_donation)

        eligible_names = set(Donor.available_for_donation_qs().values_list('name', flat=True))
        self.assertEqual(eligible_names, {'Legacy Donor', 'Donor 90'})

        with override_settings(DONATION_COOLDOWN_DAYS=120):
            self.assertFalse(donor_90.is_available_for_donation)
            self.assertEqual(donor_90.next_available_date, today + timedelta(days=30))

    def test_donor_register_links_user_and_profile_flow(self):
        self.client.force_login(self.user1)

        response = self.client.post(
            reverse('donor_register'),
            {
                'name': 'Ali Khan',
                'phone': '03001234567',
                'blood_group': 'A+',
                'city': 'Karachi',
            },
        )
        self.assertRedirects(response, reverse('my_profile'))

        donor = Donor.objects.get(user=self.user1)
        self.assertEqual(donor.phone, '+923001234567')

        # Re-visiting donor_register redirects to my_profile
        res_again = self.client.get(reverse('donor_register'))
        self.assertRedirects(res_again, reverse('my_profile'))

        # Create another donor to ensure user1 cannot affect user2
        other = Donor.objects.create(
            user=self.user2,
            name='Sara Bibi',
            phone='+923009876543',
            blood_group='B+',
            city='Islamabad',
        )

        # Update own profile (phone, city, availability)
        res_update = self.client.post(
            reverse('my_profile'),
            {
                'phone': '03005555555',
                'city': 'Lahore',
                'is_available': 'on',
                'blood_group': 'O-',  # ignored by DonorProfileForm
            },
        )
        self.assertRedirects(res_update, reverse('my_profile'))
        donor.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(donor.phone, '+923005555555')
        self.assertEqual(donor.city, 'Lahore')
        self.assertEqual(donor.blood_group, 'A+')
        self.assertTrue(donor.is_available)
        self.assertEqual(other.phone, '+923009876543')

        # Disabling availability via My Profile hides donor from Find Donors
        res_disable = self.client.post(
            reverse('my_profile'),
            {
                'phone': '03005555555',
                'city': 'Lahore',
            },
        )
        self.assertRedirects(res_disable, reverse('my_profile'))
        donor.refresh_from_db()
        self.assertFalse(donor.is_available)
        self.assertNotContains(self.client.get(reverse('find_donors')), 'Ali Khan')
        self.assertContains(self.client.get(reverse('my_profile')), 'Unavailable')

        # Re-enabling availability makes donor visible again
        self.client.post(
            reverse('my_profile'),
            {
                'phone': '03005555555',
                'city': 'Lahore',
                'is_available': 'on',
            },
        )
        donor.refresh_from_db()
        self.assertTrue(donor.is_available)

        # Visible in Find Donors before donating
        res_find = self.client.get(reverse('find_donors'))
        self.assertContains(res_find, 'Ali Khan')

        # GET to mark_donated should not be allowed
        self.assertEqual(self.client.get(reverse('mark_donated')).status_code, 405)

        # Profile shows "I Have Donated Blood" button before donating
        res_profile_before = self.client.get(reverse('my_profile'))
        self.assertContains(res_profile_before, 'I Have Donated Blood')

        # POST "I Have Donated Blood" sets last_donation_date to today and hides from Find Donors
        res_donated = self.client.post(reverse('mark_donated'))
        self.assertRedirects(res_donated, reverse('my_profile'))
        donor.refresh_from_db()
        self.assertEqual(donor.last_donation_date, timezone.localdate())

        # Duplicate donation submission while restricted must be blocked without changing date
        donor.last_donation_date = timezone.localdate() - timedelta(days=10)
        donor.save(update_fields=['last_donation_date'])
        res_dup = self.client.post(reverse('mark_donated'))
        self.assertRedirects(res_dup, reverse('my_profile'))
        donor.refresh_from_db()
        self.assertEqual(donor.last_donation_date, timezone.localdate() - timedelta(days=10))

        res_find_after = self.client.get(reverse('find_donors'))
        self.assertNotContains(res_find_after, 'Ali Khan')

        # Profile shows restriction status, start date, next eligible date, and remaining days
        res_profile = self.client.get(reverse('my_profile'))
        self.assertContains(res_profile, 'You are currently restricted from donating blood.')
        self.assertContains(res_profile, 'Your next eligible donation date is:')
        self.assertContains(res_profile, '80 day')

        # After 90 days pass, donor appears again and sees eligible message
        donor.last_donation_date = timezone.localdate() - timedelta(days=90)
        donor.save(update_fields=['last_donation_date'])
        res_profile_eligible = self.client.get(reverse('my_profile'))
        self.assertContains(res_profile_eligible, 'You are now eligible to donate blood again.')
        res_find_back = self.client.get(reverse('find_donors'))
        self.assertContains(res_find_back, 'Ali Khan')

    def test_find_donors_privacy_filters_and_pagination(self):
        for i in range(15):
            Donor.objects.create(
                name=f'Donor {i:02d}',
                phone=f'+9230010000{i:02d}',
                blood_group='B+' if i < 13 else 'O-',
                city='Lahore' if i < 13 else 'Multan',
                is_available=True,
            )

        # Cooldown donor should never appear
        Donor.objects.create(
            name='Recent Donor',
            phone='+923009999999',
            blood_group='B+',
            city='Lahore',
            last_donation_date=timezone.localdate() - timedelta(days=10),
        )

        # Logged-out user: sees names, filters, pagination, but NO phone numbers
        res_anon = self.client.get(reverse('find_donors'))
        self.assertEqual(res_anon.status_code, 200)
        self.assertEqual(len(res_anon.context['donors']), 12)
        self.assertEqual(res_anon.context['donors'].paginator.count, 15)
        self.assertContains(res_anon, 'Login to view phone number')
        self.assertContains(res_anon, reverse('login'))
        self.assertNotContains(res_anon, '+9230010000')
        self.assertNotContains(res_anon, 'Recent Donor')

        # Logged-out page 2
        res_page2 = self.client.get(reverse('find_donors'), {'page': 2})
        self.assertEqual(len(res_page2.context['donors']), 3)

        # Filter by blood_group and city
        res_filtered = self.client.get(
            reverse('find_donors'),
            {'blood_group': 'O-', 'city': 'mult'},
        )
        self.assertEqual(res_filtered.context['donors'].paginator.count, 2)
        self.assertContains(res_filtered, 'Donor 13')
        self.assertNotContains(res_filtered, 'Donor 00')

        # Logged-in user sees phone numbers
        self.client.force_login(self.user1)
        res_auth = self.client.get(reverse('find_donors'))
        self.assertContains(res_auth, 'tel:+9230010000')

    def test_blood_request_urgency_fulfilled_and_matching_donors(self):
        Donor.objects.create(
            name='Eligible AB+',
            phone='+923111111111',
            blood_group='AB+',
            city='Lahore',
        )
        Donor.objects.create(
            name='Cooldown AB+',
            phone='+923112222222',
            blood_group='AB+',
            city='Lahore',
            last_donation_date=timezone.localdate() - timedelta(days=20),
        )
        Donor.objects.create(
            name='Eligible O-',
            phone='+923113333333',
            blood_group='O-',
            city='Lahore',
        )

        # Choices include Fulfilled and Urgent
        self.assertIn(('Fulfilled', 'Fulfilled'), BloodRequest.STATUS_CHOICES)
        self.assertIn(('Urgent', 'Urgent'), BloodRequest.URGENCY_CHOICES)

        self.client.force_login(self.user1)

        # Invalid units rejected server-side
        bad_res = self.client.post(
            reverse('blood_request'),
            {
                'patient_name': 'Patient A',
                'contact_number': '03001234567',
                'blood_group': 'AB+',
                'units_required': 0,
                'hospital_name': 'Mayo Hospital',
                'city': 'Lahore',
                'urgency': 'Urgent',
            },
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertEqual(BloodRequest.objects.count(), 0)

        # Valid urgent request
        res = self.client.post(
            reverse('blood_request'),
            {
                'patient_name': 'Patient A',
                'contact_number': '03001234567',
                'blood_group': 'AB+',
                'units_required': 2,
                'hospital_name': 'Mayo Hospital',
                'city': 'Lahore',
                'urgency': 'Urgent',
            },
            follow=True,
        )
        req = BloodRequest.objects.get(patient_name='Patient A')
        self.assertEqual(req.urgency, 'Urgent')
        self.assertEqual(req.status, 'Pending')
        self.assertRedirects(res, reverse('blood_request_detail', args=[req.pk]))
        self.assertContains(res, 'Eligible AB+')
        self.assertContains(res, '+923111111111')
        self.assertNotContains(res, 'Cooldown AB+')
        self.assertNotContains(res, 'Eligible O-')

        # Another non-staff user cannot view this patient's request detail
        self.client.force_login(self.user2)
        res_other = self.client.get(reverse('blood_request_detail', args=[req.pk]))
        self.assertEqual(res_other.status_code, 403)

    def test_patient_my_requests_and_status_visibility(self):
        req_pending = BloodRequest.objects.create(
            user=self.user1,
            patient_name='Pending Patient',
            contact_number='+923001110001',
            blood_group='A+',
            units_required=1,
            hospital_name='Jinnah Hospital',
            city='Lahore',
            status='Pending',
        )
        req_approved = BloodRequest.objects.create(
            user=self.user1,
            patient_name='Approved Patient',
            contact_number='+923001110002',
            blood_group='B+',
            units_required=2,
            hospital_name='Services Hospital',
            city='Lahore',
            status='Approved',
            urgency='Urgent',
        )
        req_rejected = BloodRequest.objects.create(
            user=self.user1,
            patient_name='Rejected Patient',
            contact_number='+923001110003',
            blood_group='O+',
            units_required=1,
            hospital_name='Mayo Hospital',
            city='Lahore',
            status='Rejected',
        )
        req_fulfilled = BloodRequest.objects.create(
            user=self.user1,
            patient_name='Fulfilled Patient',
            contact_number='+923001110004',
            blood_group='AB-',
            units_required=3,
            hospital_name='Shaukat Khanum',
            city='Lahore',
            status='Fulfilled',
        )
        other_req = BloodRequest.objects.create(
            user=self.user2,
            patient_name='Other User Patient',
            contact_number='+923001110005',
            blood_group='O-',
            units_required=1,
            hospital_name='Aga Khan',
            city='Karachi',
            status='Approved',
        )

        # Anonymous user redirected to login
        anon_res = self.client.get(reverse('my_requests'))
        self.assertEqual(anon_res.status_code, 302)

        # Fresh login as user1 (no session submitted_request_ids)
        self.client.force_login(self.user1)
        res = self.client.get(reverse('my_requests'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Pending Patient')
        self.assertContains(res, 'Approved Patient')
        self.assertContains(res, 'Rejected Patient')
        self.assertContains(res, 'Fulfilled Patient')
        self.assertContains(res, 'Pending')
        self.assertContains(res, 'Approved')
        self.assertContains(res, 'Rejected')
        self.assertContains(res, 'Fulfilled')
        self.assertNotContains(res, 'Other User Patient')

        # User1 can open their own request detail even in a fresh session
        detail_res = self.client.get(reverse('blood_request_detail', args=[req_approved.pk]))
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'Approved')

        # User1 cannot open user2's request detail
        other_detail = self.client.get(reverse('blood_request_detail', args=[other_req.pk]))
        self.assertEqual(other_detail.status_code, 403)

    def test_admin_config_actions_and_access_control(self):
        donor_admin = DonorAdmin(Donor, admin.site)
        self.assertIn('eligibility_status', donor_admin.list_display)
        self.assertEqual(donor_admin.search_fields, ('name', 'phone', 'city', 'blood_group'))
        self.assertEqual(donor_admin.list_filter, ('blood_group', 'city', 'is_available'))

        req_admin = BloodRequestAdmin(BloodRequest, admin.site)
        self.assertEqual(
            req_admin.list_display,
            ('patient_name', 'hospital_name', 'blood_group', 'units_required', 'urgency', 'status'),
        )
        self.assertEqual(req_admin.list_filter, ('status', 'urgency', 'blood_group'))
        self.assertIn('mark_rejected', req_admin.actions)

        # Regular donor user cannot access admin panel
        self.client.force_login(self.user1)
        admin_res = self.client.get('/admin/')
        self.assertEqual(admin_res.status_code, 302)
        self.assertIn('/admin/login/', admin_res['Location'])

        # Staff user can access admin and User password is stored hashed
        self.assertNotEqual(self.user1.password, 'StrongPassword123!')
        self.assertTrue(self.user1.check_password('StrongPassword123!'))
        self.client.force_login(self.staff)
        user_change = self.client.get(f'/admin/auth/user/{self.user1.pk}/change/')
        self.assertEqual(user_change.status_code, 200)
        self.assertContains(user_change, 'password/')
        self.assertNotContains(user_change, 'StrongPassword123!')

        # DonorAdmin action: Aaj blood de diya
        d = Donor.objects.create(
            name='Action Donor',
            phone='+923221111111',
            blood_group='O+',
            city='Quetta',
        )
        self.client.post(
            '/admin/core/donor/',
            {
                'action': 'mark_donated_today',
                '_selected_action': [d.pk],
            },
        )
        d.refresh_from_db()
        self.assertEqual(d.last_donation_date, timezone.localdate())

        # BloodRequestAdmin actions: Approve karo & Fulfilled mark karo
        br = BloodRequest.objects.create(
            patient_name='Action Patient',
            contact_number='+923222222222',
            blood_group='O+',
            units_required=1,
            hospital_name='Civil Hospital',
            city='Quetta',
        )
        self.client.post(
            '/admin/core/bloodrequest/',
            {
                'action': 'mark_approved',
                '_selected_action': [br.pk],
            },
        )
        br.refresh_from_db()
        self.assertEqual(br.status, 'Approved')

        self.client.post(
            '/admin/core/bloodrequest/',
            {
                'action': 'mark_fulfilled',
                '_selected_action': [br.pk],
            },
        )
        br.refresh_from_db()
        self.assertEqual(br.status, 'Fulfilled')

        self.client.post(
            '/admin/core/bloodrequest/',
            {
                'action': 'mark_rejected',
                '_selected_action': [br.pk],
            },
        )
        br.refresh_from_db()
        self.assertEqual(br.status, 'Rejected')
