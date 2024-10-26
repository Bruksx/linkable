from .models import User
from .enums import RoleChoice
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer
from django.utils import timezone


class DisallowSuspendedUsersMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if isinstance(request.user, User):
            user: User = request.user
            if user.role in [RoleChoice.ADMIN.value, RoleChoice.USER.value, RoleChoice.AUTHOR.value]:
                if user.is_suspended:
                    response = Response({
                        "code": 403,
                        "message": "This account has been suspended",
                        "data": None,
                    }, status=403)
                    response.accepted_media_type = "application/json"
                    response.renderer_context = {}
                    response.accepted_renderer = JSONRenderer()
                    response.render()
                    return response
        return response


class PingLastLoginMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if isinstance(request.user, User):
            user: User = request.user
            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])
        return response
