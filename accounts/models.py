from django.contrib.auth.models import AbstractUser
from rest_framework.permissions import BasePermission
from django.db import models


class User(AbstractUser):

    ROLE_CHOICES = [
        ('PRESIDENT', 'President'),
        ('OFFICER', 'Officer'),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='OFFICER'
    )

    @property
    def is_president(self):
        return self.role == 'PRESIDENT'

