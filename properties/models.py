from django.db import models
from django.db.models import Q
from django.utils import timezone

import builtins



class Property(models.Model):

    OCCUPANCY_CHOICES = [
        ('OCCUPIED', 'Occupied'),
        ('VACANT', 'Vacant'),
    ]

    # Property Information
    block_number = models.CharField(max_length=20)
    lot_number = models.CharField(max_length=20)

    address = models.TextField(blank=True)

    # Occupancy Information
    occupancy_status = models.CharField(
        max_length=10,
        choices=OCCUPANCY_CHOICES,
        default='VACANT'
    )

    notes = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    class Meta:

        ordering = ['block_number', 'lot_number']

        constraints = [
            models.UniqueConstraint(
                fields=['block_number', 'lot_number'],
                name='unique_block_lot'
            )
        ]


    def __str__(self):
        return f"Block {self.block_number} - Lot {self.lot_number}"

class MembershipAssignment(models.Model):

    RELATIONSHIP_CHOICES = [
        ('OWNER', 'Owner'),
        ('CO_OWNER', 'Co-owner'),
        ('HOUSEHOLD', 'Household Member'),
        ('TENANT', 'Tenant / Resident'),
        ('REPRESENTATIVE', 'Authorized Representative'),
    ]

    # Relationship to existing records
    member = models.ForeignKey(
        'members.Member',
        on_delete=models.PROTECT,
        related_name='property_assignments'
    )

    property = models.ForeignKey(
        Property,
        on_delete=models.PROTECT,
        related_name='member_assignments'
    )

    # Relationship Information
    relationship = models.CharField(
        max_length=20,
        choices=RELATIONSHIP_CHOICES,
        default='OWNER'
    )

    is_primary_contact = models.BooleanField(default=False)

    # Assignment Dates
    start_date = models.DateField(default=timezone.localdate)

    end_date = models.DateField(
        null=True,
        blank=True
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)


    class Meta:

        ordering = ['property', 'member']

        constraints = [

            models.UniqueConstraint(
                fields=['member', 'property'],
                condition=Q(end_date__isnull=True),
                name='uniq_active_member_property'
            ),

            models.UniqueConstraint(
                fields=['property'],
                condition=Q(
                    end_date__isnull=True,
                    is_primary_contact=True
                ),
                name='uniq_primary_contact_property'
            ),

        ]


    def __str__(self):

        return (
            f"{self.member} - {self.property} "
            f"({self.get_relationship_display()})"
        )

    @builtins.property
    def is_active(self):
        return self.end_date is None