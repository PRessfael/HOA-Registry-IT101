from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from properties.models import Property

from assessments.models import AssessmentCategory


class ClientAssessmentRulesTests(APITestCase):

    def setUp(self):

        User = get_user_model()

        self.president = User.objects.create_user(
            username='assessment_president',
            password='test-password-123',
            is_staff=True,
            role='PRESIDENT'
        )

        self.officer = User.objects.create_user(
            username='assessment_officer',
            password='test-password-123',
            is_staff=True,
            role='OFFICER'
        )

        self.client.force_authenticate(
            user=self.president
        )

        self.property = Property.objects.create(
            block_number='TEST',
            lot_number='101',
            occupancy_status='OCCUPIED',
            title_status='TITLED'
        )

        self.registration_category = AssessmentCategory.objects.create(
            code='registration-fee',
            name='Registration Fee',
            description='One-time registration fee',
            default_amount=Decimal('1000.00'),
            frequency='ONE_TIME',
            is_active=True
        )

        self.monthly_category = AssessmentCategory.objects.create(
            code='monthly-dues',
            name='Monthly Dues',
            description='Monthly association dues',
            default_amount=Decimal('500.00'),
            frequency='MONTHLY',
            is_active=True
        )

        self.period_start = date.today().replace(day=1)

        self.period_end = (
            self.period_start.replace(day=28)
            + timedelta(days=4)
        )

        self.period_end = self.period_end.replace(
            day=1
        ) - timedelta(days=1)

    def assessment_data(self, category):

        return {
            'property': self.property.pk,
            'category': category.pk,
            'description': 'TEST DATA',
            'period_start': self.period_start.isoformat(),
            'period_end': self.period_end.isoformat(),
            'due_date': self.period_end.isoformat()
        }

    def test_assessment_amount_comes_from_category_rate(self):

        response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.registration_category),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
            response.data
        )

        self.assertEqual(
            Decimal(response.data['amount']),
            Decimal('1000.00')
        )

        self.assertEqual(
            response.data['status'],
            'PENDING'
        )

    def test_untitled_property_cannot_be_assessed(self):

        self.property.title_status = 'UNTITLED'
        self.property.save(update_fields=['title_status'])

        response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.registration_category),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_duplicate_registration_fee_is_rejected(self):

        first_response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.registration_category),
            format='json'
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
            first_response.data
        )

        second_response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.registration_category),
            format='json'
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_duplicate_monthly_assessment_is_rejected(self):

        first_response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.monthly_category),
            format='json'
        )

        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
            first_response.data
        )

        second_response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.monthly_category),
            format='json'
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_regular_officer_cannot_create_assessment(self):

        self.client.force_authenticate(
            user=self.officer
        )

        response = self.client.post(
            reverse('api-assessments-list'),
            self.assessment_data(self.registration_category),
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )