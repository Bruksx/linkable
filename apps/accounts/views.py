from rest_framework import generics
from . import serializers as account_serializers
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from core.mixins import ValidateSerializerMixin
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404
from django.db import transaction
from .models import VerificationCode, User
from config import settings
from admin_users.serializers import SubScriptionSerializer
from admin_users.models import Subscription
from .forms import LoginForm
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from django.urls import reverse


def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                # Redirect to a success page (you can change the 'home' URL name as needed)
                return redirect(reverse('home'))
            else:
                # If the authentication fails
                form.add_error(None, "Invalid username or password")
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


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
            "info@link-able.com",
            [email,]
        )
        return Response({
            "message":"Verification code has been sent! Check your email"
        })


class AccountViews(generics.GenericAPIView, ValidateSerializerMixin):

    def get_serializer(self, *args, **kwargs):
        if self.request.method == "PATCH":
            self.serializer_class = account_serializers.UpdateAccountSerializer
            return account_serializers.UpdateAccountSerializer
        if self.request.method == "POST":
            self.serializer_class = account_serializers.CreateAccountSerializer
            return account_serializers.CreateAccountSerializer

    @transaction.atomic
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
                user.set_password(valid_data["password"])
                user.save()
                user.create_stripe_customer()
                return Response({
                    "message":"Account Created!",
                    "user": account_serializers.AuthUserSerializer(user).data
                })
        return Response({
            "message":"Incorrect Otp"
        }, 400)
    
    def patch(self, request, **args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        password = valid_data.pop("password")
        new_passwrod = valid_data.pop("new_password")
        if not user.check_password(password):
            return Response(400, {
                "detail": "Incorrect Password"
            })
        for attr in dict(**valid_data):
            setattr(user, attr, dict(**valid_data).get(attr))
        if new_passwrod:
            user.set_password(new_passwrod)
        user.save()
        return Response({
            "user": account_serializers.UserDetailSerializer(user).data
        })
    
    def get(self, request, **args):
        user: User = request.user
        return Response({
            "user": account_serializers.UserProfileSerializer(user).data
        })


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
        url = f"{settings.FRONTEND_BASEURL}reset-password?token={token}"
        send_mail(
            "OTP",
            f"{url}",
            "info@link-able.com",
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


class Login(generics.GenericAPIView, ValidateSerializerMixin):
    serializer_class = account_serializers.LoginSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        user = User.objects.filter(email=valid_data["email"]).first()
        if user:
            if user.check_password(valid_data["password"]):
                return Response({
                    "user": account_serializers.AuthUserSerializer(user).data
                })
        return Response({
            "detail": "Invalid Login Credentials!"
        })


class SubscriptionViews(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.SubScriptionSerializer
    
    def get(self, request, **args):
        subscriptions = Subscription.objects.order_by("updated_at")
        page = self.paginate_queryset(subscriptions)
        context = {"request": request}
        response = self.get_paginated_response(self.serializer_class(page, many=True, context=context).data)
        return response


class CreatePaymentMethod(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, **args):
        user: User = request.user
        payment_method = user.create_stripe_payment_method()
        return Response({
            "details": "created",
            "payment_method": payment_method,
        })
    

class AttachPaymentMethod(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.AttachPaymentMethodSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        try:
            payment_method = user.attach_payment_method(valid_data["payment_method_id"])
            return Response({
                "details": "attached",
                "stripe_customer": payment_method
            })
        except:
            return Response({
                "details": "payment method error",
                "stripe_customer": {}
            }, 400)


class SetPlan(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, **args):
        plan = get_object_or_404(Subscription, uid=request.data.get("subscription_uid"))
        user: User = request.user
        stripe_customer = user.retrieve_stripe_customer()
        if stripe_customer:
            if not stripe_customer["invoice_settings"].get("default_payment_method"):
                return Response({
                    "details": "User cannot select plan until you attach a Verified Payment Method" 
                }, 403)
        if user.plan == plan:
            return Response({
                    "details": "You are already on this plan" 
                }, 400)
        if not user.plan or not user.stripe_subscription_id:
            user.plan = plan
            user.save()
            user.create_stripe_subscription()
            url = user.get_latest_subscription_invoice_url()
            return Response({
                        "url": url,
                        "user": account_serializers.UserDetailSerializer(user).data
                    })
        else:
            user.plan = plan
            user.save()
            user.update_stripe_subscription()
            url = user.get_latest_subscription_invoice_url()
            return Response({
                        "url": url,
                        "user": account_serializers.UserDetailSerializer(user).data
                    })

        


class HasStripePaymentMethod(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        user: User = request.user
        stripe_customer = user.retrieve_stripe_customer()
        if stripe_customer:
            if stripe_customer["invoice_settings"].get("default_payment_method"):
                return Response(True)