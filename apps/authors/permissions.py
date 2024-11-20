from rest_framework.permissions import BasePermission
from accounts.enums import TypeChoice


class IsAuthor(BasePermission):
    def has_permission(self, request, view):
        return request.user.type == TypeChoice.AUTHOR.value