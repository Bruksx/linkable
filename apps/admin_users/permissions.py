from rest_framework.permissions import BasePermission, IsAuthenticated
from accounts.models import User
from accounts.enums import TypeChoice


class IsLinkableAdmin(BasePermission):
    def has_permission(self, request, view):
        user: User = request.user
        return user.type == TypeChoice.ADMIN.value