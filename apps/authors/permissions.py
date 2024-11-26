from rest_framework.permissions import BasePermission
from accounts.enums import TypeChoice
from accounts.models import User


class IsAuthor(BasePermission):
    def has_permission(self, request, view):
        return request.user.type == TypeChoice.AUTHOR.value


class HasSetupPayouts(BasePermission):
    message = "Please complete the Stripe payout setup before proceeding with this action"
    
    def has_permission(self, request, view):
        user: User = request.user
        return user.stripe_has_capabilities