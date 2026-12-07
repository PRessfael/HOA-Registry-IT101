from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from properties.models import Property


class AssessmentCategory(models.Model):

    FREQUENCY_CHOICES = [
        ('ONE_TIME', 'One Time'),
        ('MONTHLY', 'Monthly'),
        ('QUARTERLY', 'Quarterly'),
        ('ANNUALLY', 'Annually'),
    ]

    code = models.SlugField(
        max_length=40,
        unique=True
    )

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    default_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[
            MinValueValidator(Decimal('0.00'))
        ]
    )

    frequency = models.CharField(
        max_length=10,
        choices=FREQUENCY_CHOICES,
        default='ONE_TIME'
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)


    class Meta:
        ordering = ['name']


    def __str__(self):
        return self.name


class Assessment(models.Model):

    STATUS_CHOICES = [
        ('PENDING', 'Pending Verification'),
        ('VERIFIED', 'Verified'),
        ('REJECTED', 'Rejected'),
        ('VOID', 'Voided'),
    ]

    # Related records
    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name='assessments'
    )

    category = models.ForeignKey(
        AssessmentCategory,
        on_delete=models.PROTECT,
        related_name='assessments'
    )

    # Financial Information
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal('0.01'))
        ]
    )

    description = models.TextField()

    # Billing Period
    period_start = models.DateField(
        null=True,
        blank=True
    )

    period_end = models.DateField(
        null=True,
        blank=True
    )

    due_date = models.DateField()

    # Verification
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_assessments',
        null=True,
        blank=True
    )

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='verified_assessments',
        null=True,
        blank=True
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='cancelled_assessments'
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True
    )

    cancellation_reason = models.TextField(blank=True)

    cancellation_reference = models.CharField(
        max_length=150,
        blank=True
    )

    verification_notes = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)


    class Meta:
        ordering = ['-created_at']


    def clean(self):

        super().clean()

        if (
            self.period_start and
            self.period_end and
            self.period_end < self.period_start
        ):

            raise ValidationError({
                'period_end': 'The billing period cannot end before it starts.'
            })


    def __str__(self):

        return (
            f"{self.category.name} - "
            f"{self.property} - "
            f"₱{self.amount}"
        )

class AssessmentRateHistory(models.Model):

    category = models.ForeignKey(
        AssessmentCategory,
        on_delete=models.PROTECT,
        related_name='rate_history'
    )

    previous_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    new_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    effective_date = models.DateField()

    reason = models.TextField()

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_date', '-created_at']