from rest_framework.permissions import BasePermission


class IsStaffUser(BasePermission):

    message = 'You are not authorized to access this resource.'

    def has_permission(self, request, view):

        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_staff
        )

class IsPresident(BasePermission):

    message = 'Only the HOA President may perform this operation.'

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        return bool(
            user.is_staff
            and getattr(user, 'role', None) in ['PRESIDENT','admin',])