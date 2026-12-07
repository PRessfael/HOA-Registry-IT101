from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from members.models import Member


class FormsLibraryTests(TestCase):

    def setUp(self):

        User = get_user_model()

        self.officer = User.objects.create_user(
            username='forms_test_officer',
            password='test-password-123',
            is_staff=True
        )

        self.client.force_login(self.officer)

    def test_forms_library_page(self):

        response = self.client.get(
            reverse('reports:forms_library')
        )

        self.assertEqual(response.status_code, 200)

    def test_blank_member_form_download(self):

        response = self.client.get(
            reverse(
                'reports:blank_form_pdf',
                kwargs={'form_type': 'member-registration'}
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response['Content-Type'],
            'application/pdf'
        )

        self.assertTrue(
            response.content.startswith(b'%PDF-')
        )

    def test_completed_member_form_download(self):

        member = Member.objects.create(
            first_name='Test',
            last_name='Member',
            email='test.member@example.com',
            contact_number='09170000001',
            address='TEST DATA',
            status='ACTIVE'
        )

        response = self.client.get(
            reverse(
                'reports:completed_form_pdf',
                kwargs={'form_type': 'member-registration'}
            ),
            {'record_id': member.pk}
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response['Content-Type'],
            'application/pdf'
        )

        self.assertTrue(
            response.content.startswith(b'%PDF-')
        )

    def test_non_staff_cannot_access_forms_library(self):

        User = get_user_model()

        regular_user = User.objects.create_user(
            username='forms_regular_user',
            password='test-password-123',
            is_staff=False
        )

        self.client.force_login(regular_user)

        response = self.client.get(
            reverse('reports:forms_library')
        )

        self.assertEqual(response.status_code, 403)