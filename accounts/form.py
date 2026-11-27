from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError


class OfficerAuthenticationForm(AuthenticationForm):

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not user.is_staff:
            raise ValidationError(
                "This account is not authorized to access the officer portal."
            )