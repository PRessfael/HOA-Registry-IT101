from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

class Payment(models.Model):

    METHOD_CHOICES = [('CASH', 'Cash'), ('OTHER', 'Other')]

    STATUS_CHOICES = [('CONFIRMED', 'Confirmed'), ('VOID', 'Voided'),]

    # Related Records
    property = models.ForeignKey('properties.Property', on_delete=models.PROTECT, related_name='payments')
    
    payer = models.ForeignKey('members.Member', on_delete=models.PROTECT, related_name='payments_made')

    # Payment Information
    amount = models.DecimalField(max_digits = 10, decimal_places = 2, validators = [MinValueValidator(Decimal('0.01'))])

    payment_date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(max_length = 15, choices = METHOD_CHOICES, default = 'CASH')
    reference_number = models.CharField(max_length = 100, blank = True)
    notes = models.TextField(blank=True)

    # Payment Status
    status = models.CharField(max_length = 10, choices = STATUS_CHOICES, default = 'CONFIRMED')

    # Recorded By
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete = models.PROTECT, related_name='received_payments')

    paid_by_occupant = models.ForeignKey('properties.Occupant', on_delete=models.PROTECT, null=True, blank=True, related_name='payments_made')
    paid_by_name = models.CharField(max_length = 255, blank = True)
    paid_by_relationship = models.CharField(max_length = 100, blank = True)

    # Void Information
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='voided_payments', null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        ordering = ['-payment_date', '-created_at']

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name='payment_amount_positive'
            )
        ]


    def __str__(self):

        return (
            f"Payment #{self.pk} - "
            f"₱{self.amount}"
        )


class PaymentAllocation(models.Model):

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name='allocations'
    )

    assessment = models.ForeignKey(
        'assessments.Assessment',
        on_delete=models.PROTECT,
        related_name='payment_allocations'
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal('0.01'))
        ]
    )

    created_at = models.DateTimeField(auto_now_add=True)


    class Meta:

        ordering = ['created_at']

        constraints = [

            models.UniqueConstraint(
                fields=['payment', 'assessment'],
                name='unique_payment_assessment'
            ),

            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name='allocation_amount_positive'
            ),

        ]


    def __str__(self):

        return (
            f"Payment #{self.payment.pk} allocated to "
            f"Assessment #{self.assessment.pk}"
        )

    def clean(self):

        from django.core.exceptions import ValidationError

        super().clean()

        if self.payment_id and self.assessment_id:

            if (
                self.payment.property_id !=
                self.assessment.property_id
            ):

                raise ValidationError(
                    'The payment and assessment must belong to the same property.'
                )


class AccountLedgerEntry(models.Model):

    ENTRY_TYPE_CHOICES = [
        ('DEBIT', 'Debit'),
        ('CREDIT', 'Credit'),
    ]

    SOURCE_TYPE_CHOICES = [
        ('OPENING_BALANCE', 'Opening Balance'),
        ('ASSESSMENT', 'Assessment'),
        ('PAYMENT', 'Payment Collection'),
        ('ADJUSTMENT', 'Financial Adjustment'),
        ('REFUND', 'Refund'),
        ('CANCELLATION', 'Assessment Cancellation'),
    ]

    awardee = models.ForeignKey('members.Member', on_delete=models.PROTECT, related_name='ledger_entries')

    property = models.ForeignKey('properties.Property', on_delete=models.PROTECT, related_name='ledger_entries')

    category = models.ForeignKey('assessments.AssessmentCategory',on_delete=models.PROTECT, null = True, blank = True,  related_name='ledger_entries')

    assessment = models.ForeignKey('assessments.Assessment', on_delete=models.PROTECT, null=True, blank=True, related_name='ledger_entries')

    payment = models.ForeignKey('payments.Payment', on_delete=models.PROTECT, null = True, blank = True, related_name = 'ledger_entries')

    adjustment = models.ForeignKey('payments.FinancialAdjustment', on_delete=models.PROTECT, null=True, blank=True, related_name='ledger_entries')

    entry_type = models.CharField(max_length=10, choices=ENTRY_TYPE_CHOICES)

    source_type = models.CharField(max_length=25, choices=SOURCE_TYPE_CHOICES)

    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])

    effective_date = models.DateField()

    source_key = models.CharField(max_length = 150,unique = True)

    reference = models.CharField(max_length=150, blank=True)

    description = models.TextField()

    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='recorded_ledger_entries')

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['effective_date', 'pk']
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name='ledger_entry_amount_positive')]

    def __str__(self):
        return (f'{self.entry_type} - ' f'{self.awardee} - ' f'{self.amount}')



class FinancialAdjustment(models.Model):

    KIND_CHOICES = [
        ('GENERAL', 'General Adjustment'),
        ('REFUND', 'Government Refund'),
        ('OPENING_BALANCE', 'Opening Balance'),
    ]

    ENTRY_TYPE_CHOICES = [
        ('DEBIT', 'Debit'),
        ('CREDIT', 'Credit'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('COMPLETED', 'Completed'),
    ]

    property = models.ForeignKey(
        'properties.Property',
        on_delete=models.PROTECT,
        related_name='financial_adjustments'
    )

    awardee = models.ForeignKey(
        'members.Member',
        on_delete=models.PROTECT,
        related_name='financial_adjustments'
    )

    category = models.ForeignKey(
        'assessments.AssessmentCategory',
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    assessment = models.ForeignKey(
        'assessments.Assessment',
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    # The actual confirmed payment being refunded.
    # Required for REFUND adjustments by the service layer.
    payment = models.ForeignKey(
        'payments.Payment',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='financial_adjustments'
    )

    kind = models.CharField(
        max_length=25,
        choices=KIND_CHOICES,
        default='GENERAL'
    )

    entry_type = models.CharField(
        max_length=10,
        choices=ENTRY_TYPE_CHOICES
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal('0.01'))
        ]
    )

    effective_date = models.DateField()

    reason = models.TextField()

    # External City Government authorization/reference.
    authority_reference = models.CharField(
        max_length=150,
        blank=True
    )

    # Reference proving that the actual refund was completed.
    completion_reference = models.CharField(
        max_length=150,
        blank=True
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='requested_financial_adjustments'
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='approved_financial_adjustments'
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True
    )

    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='rejected_financial_adjustments'
    )

    rejected_at = models.DateTimeField(
        null=True,
        blank=True
    )

    rejection_reason = models.TextField(blank=True)

    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='completed_financial_refunds'
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_date', '-created_at']

    def __str__(self):
        return (
            f'{self.kind} - '
            f'{self.awardee} - '
            f'{self.amount}'
        )
