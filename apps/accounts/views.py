from rest_framework import generics
from . import serializers as account_serializers
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from core.mixins import ValidateSerializerMixin
from core.serializers import NameUIDSerializer
from core.emails import send_verification_code, send_passoword_reset_email
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, get_list_or_404
from django.db import transaction
from django_q.tasks import async_task
from .models import VerificationCode, User, UserPlan, Role, UserInterest, Interest, Discovery, Transaction
from config import settings
from admin_users.models import Subscription, Resource
from .forms import LoginForm
from .enums import PlanStatus
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from django.urls import reverse
from django.db.models import Avg, Q
from backlinks.models import (
    Website, LinkList, AISearch, UserSearch, UserWebsite, SearchResult, Backlink, UserSite, Collaborator
)
from backlinks.serializers import AISearchDashboardSerializer
from backlinks.service import update_site_statuses, update_website_statuses
from admin_users.models import Support, SupportAttatchment
from core.emails import send_support_email
from datetime import datetime, timezone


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
        send_verification_code(raw_otp, email, valid_data.get("first_name", ""))
        return Response({
            "message":"Verification code has been sent! Check your email"
        })


class RoleList(generics.GenericAPIView):
    def get(self, request, *args):
        roles = Role.objects.all()
        return Response({
            "roles": NameUIDSerializer(roles, many=True).data
        })


class DiscoveryList(generics.GenericAPIView):
    def get(self, request, *args):
        discoveries = Discovery.objects.all()
        return Response({
            "discoveries": NameUIDSerializer(discoveries, many=True).data
        })


class InterestList(generics.GenericAPIView):
    def get(self, request, *args):
        interests = Interest.objects.all()
        return Response({
            "interests": NameUIDSerializer(interests, many=True).data
        })


class Onboard(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.OnboardingSerializer

    @transaction.atomic
    def post(self, request, *args):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        role = get_object_or_404(Role, uid=valid_data["role_uid"])
        discovery = get_object_or_404(Discovery, uid=valid_data["discovery_uid"])
        interests = get_list_or_404(Interest, uid__in=valid_data["interests"])
        user.role = role
        user.discovery = discovery
        user.save()
        UserInterest.objects.filter(user=user).delete()
        for interest in interests:
            user_interest = UserInterest(user=user, interest=interest)
            user_interest.save()
        return Response({
            "user": account_serializers.UserProfileSerializer(user).data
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
                collaborations = Collaborator.objects.filter(email=user.email)
                for collab in collaborations:
                    collab.user = user
                    collab.save()
                user.set_password(valid_data["password"])
                user.save()
                user.create_stripe_customer()
                return Response({
                    "message":"Account Created!",
                    "user": account_serializers.AuthUserSerializer(user).data
                })
        return Response({
            "message":"Incorrect code. Please check and try again."
        }, 400)
    
    def patch(self, request, **args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        for attr in dict(**valid_data):
            setattr(user, attr, dict(**valid_data).get(attr))
        user.save()
        return Response({
            "user": account_serializers.UserDetailSerializer(user).data
        })
    
    def get(self, request, **args):
        user: User = request.user
        return Response({
            "user": account_serializers.UserProfileSerializer(user).data
        })


class UpdatePasswordView(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.UpdatePasswordSerializer

    def post(self, request, **args):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        if not user.check_password(valid_data["password"]):
            return Response({
                "detail": "Incorrect Password"
            }, 400)
        user.set_password(valid_data["new_password"])
        user.save()
        return Response({
            "detail": "password updated"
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
        send_passoword_reset_email(user)
        return Response({
            "message":"Password reset link has been sent"
        })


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
                if user.is_suspended:
                    return Response({
                        "details": "Not allowed! Your account is currently suspended"
                    }, 403)
                return Response({
                    "user": account_serializers.AuthUserSerializer(user).data
                })
        return Response({
            "details": "Invalid Login Credentials!"
        }, 403)


class SubscriptionViews(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.SubScriptionSerializer
    
    def get(self, request, **args):
        subscriptions = Subscription.objects.order_by("price_per_month")
        page = self.paginate_queryset(subscriptions)
        context = {"request": request}
        response = self.get_paginated_response(self.serializer_class(page, many=True, context=context).data)
        return response


class CreatePaymentMethod(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, **args):
        user: User = request.user
        type = request.data.get("type")
        payment_method = user.create_stripe_payment_method()
        return Response({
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
        except Exception as e:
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
        if user.plan == plan:
            return Response({
                    "details": "You are already on this plan" 
                }, 400)
        if stripe_customer:
            if not stripe_customer["invoice_settings"].get("default_payment_method"):
                return Response({
                    "details": "User cannot select plan until you attach a Verified Payment Method" 
                }, 403)
            
        if not user.plan or not user.stripe_subscription_id:
            user.plan = plan
            user.plan_status = PlanStatus.ACTIVE.value
            user.save()
            
            for _ in range(plan.searches_per_month):
                user_search = UserSearch(
                    user=user
                )
                user_search.save()
            for _ in range(plan.sites_on_linked_list):
                user_site = UserSite(
                    user=user
                )
                user_site.save()
        
            if plan.websites_per_month:
                for _ in range(plan.websites_per_month):
                    user_website = UserWebsite(user=user)
                    user_website.save()
            sub = user.create_stripe_subscription()
            url = ""
            if plan.price_per_month:
                client_secret = sub.latest_invoice.payment_intent.client_secret
            else:
                client_secret = ""

            user_plan = UserPlan(
                user=user,
                plan=plan,
                next_billing_date=datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
                type=UserPlan.PlanType.UPDATE.value
            )
            user_plan.save()
            update_site_statuses(user)
            update_website_statuses(user)
            return Response({
                        "client_secret": client_secret,
                        "url":url,
                        "user": account_serializers.UserProfileSerializer(user).data
                    })
        else:
            invoice_immediately = False
            billing_cycle_anchor = "unchanged"
            old_plan: Subscription = user.plan
            user.plan = plan
            user.plan_status = PlanStatus.ACTIVE.value
            user.save()
            url = ""
            async_task(user.add_subscription_items)
            if plan.price_per_month > old_plan.price_per_month:
                invoice_immediately = True
                billing_cycle_anchor = "now"
            sub = user.update_stripe_subscription(
                plan, 
                invoice_immediately=invoice_immediately,
                billing_cycle_anchor=billing_cycle_anchor
            )
            
            user_plan = UserPlan(
                user=user,
                plan=plan,
                next_billing_date=datetime.fromtimestamp(sub.current_period_end, tz=timezone.utc),
                type=UserPlan.PlanType.UPDATE.value,
            )
            user_plan.save()
            update_site_statuses(user)
            update_website_statuses(user)
            return Response({
                "url": "",
                "user": account_serializers.UserProfileSerializer(user).data
            })

        


"""class HasStripePaymentMethod(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        user: User = request.user
        stripe_customer = user.retrieve_stripe_customer()
        if stripe_customer:
            if stripe_customer["invoice_settings"].get("default_payment_method"):
                return Response(True)"""


class Dashboard(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, format=None):
        user: User = request.user
        my_websites = Website.objects.filter(user=user).count()
        my_backlinks = Backlink.objects.filter(user=request.user).count()
        backlink_opportunities = SearchResult.objects.filter(ai_search__user=user).count()
        average_cost_per_link = Backlink.objects.filter(user=user).aggregate(Avg("price"))["price__avg"]
        has_website = True if my_websites else False
        has_linked_list = LinkList.objects.filter(user=user).exists()
        has_ai_search = AISearch.objects.filter(user=user).exists()
        recent_searches = AISearch.objects.filter(user=user).order_by("-created_at")[:10]
        recent_searches_json = AISearchDashboardSerializer(recent_searches, many=True).data
        average_cost_per_link = average_cost_per_link if average_cost_per_link else 0
        
        return Response(
            {
                "my_websites": my_websites,
                "my_backlinks": my_backlinks,
                "backlink_opportunities": backlink_opportunities,
                "average_cost_per_link": str(round(average_cost_per_link)),
                "has_website": has_website,
                "has_linked_list": has_linked_list,
                "has_ai_search": has_ai_search,
                "recent_searches": recent_searches_json,
            }
        )


class ContactSales(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, **args):
        user: User = request.user
        user.has_contacted_sales = True
        user.save(update_fields=["has_contacted_sales"])
        return Response({
            "user": account_serializers.UserProfileSerializer(user).data
        })


class CreateSupport(generics.GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.CreateSupportSerializer

    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        support = Support(
            sender=request.user,
            subject=valid_data.get("subject"),
            body=valid_data.get("body")
        )
        support.save()
        for attachment_data in valid_data.get("attachments", []):
            support_attachment = SupportAttatchment(
                support=support,
                file=attachment_data["file"],
            )
            support_attachment.save()
        send_support_email(support)
        return Response({
            "detail": "success"
        })


class ResourceList(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = account_serializers.CreateSupportSerializer

    def get(self, request, **args):
        search = request.GET.get("search")
        resources = Resource.objects.all()
        if search:
            resources = resources.filter(
                Q(name__icontains=search) |
                Q(subtitle__icontains=search) |
                Q(link__icontains=search) |
                Q(description__icontains=search)
            )
        return Response({
            "resources": account_serializers.ResourceSerializer(resources, many=True).data
        })


class TransactionList(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        transactions = Transaction.objects.filter(user=request.user)
        page = self.paginate_queryset(transactions)
        return self.get_paginated_response(account_serializers.TransactionSerializer(page, many=True).data)