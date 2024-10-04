from rest_framework import generics
from . import serializers as account_serializers
from rest_framework.response import Response
from core.mixins import ValidateSerializerMixin
from django.core.mail import send_mail
from .models import VerificationCode, User
from config import settings


class SendOTP(generics.GenericAPIView, ValidateSerializerMixin):
    serializer_class = account_serializers.EmailInputSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        email=valid_data["email"]
        existing_user = User.objects.filter(email=email).exists()
        if existing_user:
            return Response({
                "message":"an account with this email already exists"
            }, 400)
        raw_otp = VerificationCode(
            email=email
        ).save()
        send_mail(
            "OTP",
            f"{raw_otp}",
            "from@mail.com",
            [email,]
        )
        return Response({
            "message":"Verification code has been sent! Check your email"
        })


class CreateAccountView(generics.GenericAPIView, ValidateSerializerMixin):
    serializer_class = account_serializers.CreateAccountSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        email = valid_data["email"]
        existing_user = User.objects.filter(email=email).exists()
        if existing_user:
            return Response({
                "message":"an account with this email already exists"
            }, 400)
        verification_code = VerificationCode.objects.filter(email=email).last()
        if verification_code:
            if verification_code.verify_code(valid_data["otp"]):
                valid_data.pop("otp")
                user = User(**valid_data, username=None)
                user.save()
                return Response({
                    "message":"Account Created!",
                    "user": account_serializers.AuthUserSerializer(user).data
                })
        return Response({
            "message":"Incorrect Otp"
        }, 400)


class SendPasswordResetLink(generics.GenericAPIView, ValidateSerializerMixin):
    serializer_class = account_serializers.EmailInputSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        user = User.objects.filter(email=valid_data["email"]).first()
        if not user:
            return Response({
                "message":"an account with this email does not exists"
            }, 400)
        token = user.get_password_reset_token()
        url = f"{settings.FRONTEND_BASEURL}setpassword?token={token}"
        send_mail(
            "OTP",
            f"{url}",
            "from@mail.com",
            [user.email,]
        )
        return Response({
            "message":"Password reset link has been sent"
        }, 400)


class ResetPassword(generics.GenericAPIView, ValidateSerializerMixin):
    serializer_class = account_serializers.ResetPasswordSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        password_was_reset = User.reset_password_from_token(valid_data["token"], valid_data["password"])
        if password_was_reset:
            return Response({
            "message": "Password has reset successfully"
        })
        else:
            return Response({
            "message": "Invalid URL"
        }, 400)