from .models import User
from .enums import TypeChoice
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
            if user.type in [TypeChoice.ADMIN.value, TypeChoice.USER.value, TypeChoice.AUTHOR.value]:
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


class SaveUserIPMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def get_client_ip(self, request):
        """Extract client IP address from request headers"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def __call__(self, request):
        response = self.get_response(request)
        if isinstance(request.user, User):
            ip = self.get_client_ip(request)
            if ip and request.user.last_login:
                User.objects.filter(pk=request.user.pk).update(ip_address=ip)
        return response


class DisallowUnsetPasswordMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if isinstance(request.user, User):
            user: User = request.user
            if not user.has_changed_password:
                response = Response({
                    "code": 403,
                    "message": "Not allowed! Please reset your password before taking any action",
                    "data": None,
                }, status=403)
                response.accepted_media_type = "application/json"
                response.renderer_context = {}
                response.accepted_renderer = JSONRenderer()
                response.render()
                return response
        return response