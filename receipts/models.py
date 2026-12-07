from django.conf import settings
from django.db import models
from django.utils import timezone



class Receipt(models.Model):

    STATUS_CHOICES = [
        ('ISSUED', 'Issued'),
        ('VOID', 'Voided'),
    ]

    # Connected Payment
    payment = models.OneToOneField(
        'payments.Payment',
        on_delete=models.PROTECT,
        related_name='receipt'
    )

    # Receipt Identification
    receipt_number = models.CharField(
        max_length=50,
        unique=True
    )

    issue_date = models.DateField(
        default=timezone.localdate
    )

    issued_at = models.DateTimeField(
        auto_now_add=True
    )

    # Snapshot of Payment Information
    payer_name = models.CharField(max_length=255)

    property_description = models.CharField(max_length=255)

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    payment_date = models.DateField()

    payment_method = models.CharField(max_length=50)

    reference_number = models.CharField(
        max_length=100,
        blank=True
    )

    received_by_name = models.CharField(max_length=255)

    # Receipt Issuance
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='issued_receipts'
    )

    issued_by_name = models.CharField(max_length=255)

    # Receipt Status
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='ISSUED'
    )

    # Void Information
    voided_at = models.DateTimeField(
        null=True,
        blank=True
    )

    void_reason = models.TextField(blank=True)


    class Meta:
        ordering = ['-issued_at']


    def __str__(self):
        return self.receipt_number