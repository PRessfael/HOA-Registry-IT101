from django.conf import settings
from django.db import models


class FinancialReportVerification(models.Model):

    report_type = models.CharField(max_length=50)

    period_start = models.DateField()

    period_end = models.DateField()

    version = models.PositiveIntegerField(default=1)

    snapshot = models.JSONField(default=dict)

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT
    )

    verified_at = models.DateTimeField(auto_now_add=True)

    verification_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-verified_at']

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'report_type', 'period_start',
                    'period_end', 'version',],
            name='unique_financial_report_version',
        )
    ]
        
    def __str__(self):

        return (
            f'{self.report_type} - '
            f'{self.period_start} to {self.period_end}'
        )