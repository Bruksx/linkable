from rest_framework.permissions import BasePermission


class BaseLinkableUserPermission(BasePermission):
    def has_permission(self, request, view):
        super().has_permission(request, view)
        if not request.user.is_suspended:
            self.message = "Your account is currently suspended!"
            return False
        return True