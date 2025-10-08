from django.db import models
import stripe.error
from datetime import datetime
from core.models import BaseModel
from django.contrib.auth.models import BaseUserManager, AbstractUser
from django_softdelete.managers import SoftDeleteManager
from .enums import TypeChoice, PlanStatus
import string
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
import random
from datetime import timedelta
from rest_framework_simplejwt.tokens import RefreshToken
import jwt
import time
from config import settings
import stripe
from core.enums import BaseEnum
from admin_users.models import Subscription
from typing import Literal


stripe.api_key = settings.STRIPE_SECRET_KEY


class CustomUserManager(BaseUserManager, SoftDeleteManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(username=username.strip(), email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(username, email, password, **extra_fields)



class Role(BaseModel):
    name = models.CharField(max_length=64)

    def __str__(self) -> str:
        return self.name


# Create your models here.
class User(AbstractUser, BaseModel):
    type = models.CharField(max_length=16, default=TypeChoice.USER.value, choices=TypeChoice.choices())
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True)
    objects = CustomUserManager()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    has_changed_password = models.BooleanField(default=True)

    discovery = models.ForeignKey("Discovery", on_delete=models.SET_NULL, null=True, blank=True)


    plan = models.ForeignKey("admin_users.Subscription", on_delete=models.DO_NOTHING, null=True, blank=True)
    plan_status = models.CharField(null=True, choices=PlanStatus.choices(), blank=True)
    plan_set_at = models.DateTimeField(null=True, blank=True)

    username = models.CharField(max_length=64, null=True, unique=True, blank=True)
    profile_picture = models.ImageField(null=True, upload_to="media/profile-picture/", blank=True)
    is_suspended = models.BooleanField(default=False, blank=True)
    stripe_customer_id = models.CharField(unique=True, null=True, blank=True)
    stripe_subscription_id = models.CharField(unique=True, null=True, blank=True)
    stripe_account_id = models.CharField(unique=True, null=True, blank=True)
    stripe_person_created = models.BooleanField(default=False)
    stripe_has_capabilities = models.BooleanField(default=False)

    has_contacted_sales = models.BooleanField(default=False)
    backlink_price = models.DecimalField(null=True, blank=True, decimal_places=2, max_digits=11)

    last_viewed_link_request = models.DateTimeField(auto_now_add=True, null=True)
    admin_notes = models.TextField(null=True)

    def __str__(self) -> str:
        return self.email
    
    def get_token(self):
        refresh = RefreshToken.for_user(self)
        return str(refresh.access_token)
    
    def get_password_reset_token(self):
        payload = {"id": self.id, "timestamp": time.time()}
        return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    
    @classmethod
    def reset_password_from_token(cls, password_reset_token, new_password):
        try:
            data = jwt.decode(password_reset_token, settings.SECRET_KEY, algorithms=["HS256"])
            user = User.objects.filter(id=data["user_id"]).first()
            timestamp = datetime.fromisoformat(data["timestamp"])
            expires_at = timestamp + timedelta(minutes=15)
            if timezone.now() < expires_at:
                user.set_password(new_password)
                user.has_changed_password = True
                user.save()
                return user
        except Exception as e:
            return False
    
    def create_stripe_customer(self):
        if not self.stripe_customer_id:
            response = stripe.Customer.create(
                name=f"{self.first_name} {self.last_name}",
                email=self.email,
            )
            self.stripe_customer_id = response["id"]
            self.save()
    
    def retrieve_stripe_customer(self):
        if self.stripe_customer_id:
            return stripe.Customer.retrieve(self.stripe_customer_id)
        else:
            return {}
    
    def create_stripe_payment_method(self):
        response = stripe.PaymentMethod.create(
            type="card",
            card= {"token": "tok_visa"},
            billing_details={"name": f"{self.first_name} {self.last_name}"},
        )
        return response
    
    def attach_payment_method(self, payment_method_id):
        r = stripe.PaymentMethod.attach(
            payment_method_id,
            customer=self.stripe_customer_id,
        )
        return stripe.Customer.modify(
            self.stripe_customer_id,
            invoice_settings={
                "default_payment_method":payment_method_id,
            }
        )
    
    def get_stripe_subscription(self):
        return stripe.Subscription.retrieve(self.stripe_subscription_id)
    
    def create_stripe_subscription(self):
        subscription = stripe.Subscription.create(
            customer=self.stripe_customer_id,
            items=[{"price": self.plan.stripe_price_id}],
            payment_settings={"payment_method_types": ["card"]},
            expand=['latest_invoice.payment_intent'],
        )
        self.stripe_subscription_id = subscription["id"]
        self.save()
        return subscription

    
    def update_stripe_subscription(self, plan, invoice_immediately=False, billing_cycle_anchor:Literal["now", "unchanged"]="unchanged"):
        try:
            stripe_subscription = stripe.Subscription.retrieve(id=self.stripe_subscription_id)
            old_item_ids = [item["id"] for item in dict(stripe_subscription)["items"]["data"]]
            return stripe.Subscription.modify(
                id=stripe_subscription.id, 
                proration_behavior="always_invoice" if invoice_immediately else "none",
                items=[{"id": item_id, "deleted": True} for item_id in old_item_ids] + [{"price": plan.stripe_price_id}],
                billing_cycle_anchor=billing_cycle_anchor
            )
        except:
            return self.create_stripe_subscription()
    
    def resume_subscription(self):
        #TODO: fix subcription
        subscription = stripe.Subscription.resume(
            self.stripe_subscription_id,
            billing_cycle_anchor="now",
        )
        return subscription

    def get_latest_subscription_invoice_url(self):
        subcription = stripe.Subscription.retrieve(self.stripe_subscription_id)
        invoice = stripe.Invoice.retrieve(subcription["latest_invoice"])
        return invoice["hosted_invoice_url"]
    
    def create_stripe_account(self):
        account = stripe.Account.create(
            type="express",
            country="US",
            email=self.email,
            capabilities= {
                "card_payments": {"requested": True},
                "transfers": {"requested": True},
            },
            business_type="individual",
        )
        self.stripe_account_id = account["id"]
        self.save()
    
    def get_stripe_onboarding_link(self):
        link = stripe.AccountLink.create(
            account= self.stripe_account_id,
            refresh_url="https://example.com/reauth",
            return_url="https://example.com/return",
            type="account_onboarding",
        )
        return link["url"]
    
    def create_stripe_login_link(self):
        link = stripe.Account.create_login_link(self.stripe_account_id)
        return link["url"]
    
    def clear_unused_sub_items(self):
        from backlinks.models import UserSearch, UserWebsite, UserSite, UserAIAnchor

        UserSearch.objects.filter(user=self, ai_search=None).delete()
        UserWebsite.objects.filter(user=self, website=None).delete()
        UserSite.objects.filter(user=self, site=None).delete()
        UserAIAnchor.objects.filter(user=self, search_result=None).delete()
    
    def add_subscription_items(self):
        from backlinks.models import UserSearch, UserWebsite, UserSite, UserAIAnchor

        plan: Subscription = self.plan
        ai_anchors = []
        searches = []
        websites = []
        sites = []

        self.clear_unused_sub_items()

        for _ in range(self.plan.searches_per_month):
            user_search = UserSearch(
                user=self,
            )
            searches.append(user_search)
        UserSearch.objects.bulk_create(searches)

        if self.plan.websites_per_month:
            for _ in range(self.plan.websites_per_month):
                user_website = UserWebsite(user=self)
                websites.append(user_website)
        UserWebsite.objects.bulk_create(websites)
        if plan.ai_anchor_per_month:
            for _ in range(plan.ai_anchor_per_month):
                ai_anchor = UserAIAnchor(user=self)
                ai_anchors.append(ai_anchor)
            UserAIAnchor.objects.bulk_create(ai_anchors)

        for _ in range(plan.sites_on_linked_list):
            site = UserSite(user=self)
            sites.append(site)
        UserSite.objects.bulk_create(sites)
        return True
    
    @property
    def available_searches(self):
        from backlinks.models import UserSearch
        last_plan = UserPlan.objects.filter(user=self).last()
        if last_plan:
            used_searches = UserSearch.objects.filter(is_used=True, created_at__gt=last_plan.created_at).count()
            return last_plan.plan.searches_per_month - used_searches
    
    @property
    def available_backlink_checks(self):
        from backlinks.models import Backlink
        last_plan = UserPlan.objects.filter(user=self).last()
        if not last_plan:
            return 0
        if not last_plan.plan.backlink_checks:
            return 0
        used_checks = Backlink.objects.filter(user=self).count()
        return last_plan.plan.backlink_checks - used_checks
    
    def stripe_list_invoice(self):
        return stripe.Invoice.list(customer=self.stripe_customer_id, limit=100)


class VerificationCode(BaseModel):
    def default_code():
        characters = string.ascii_letters + string.digits
        return ''.join(random.choice(characters.upper()) for _ in range(4))

    def default_expiration():
        return timezone.now() + timedelta(minutes=5)

    email = models.EmailField()
    code = models.CharField(max_length=128, default=default_code)
    expires_at = models.DateTimeField(default=default_expiration)
    length = models.IntegerField(default=4)

    def save(self, *args, **kwargs):
        unhashed_code = self.code
        if not self.pk: 
            self.code = make_password(self.code)
        super().save(*args, **kwargs)
        return unhashed_code

    def verify_code(self, code_to_check):
        return check_password(code_to_check, self.code)

    def __str__(self):
        return f"VerificationCode(email={self.email})"
    
    def has_expired(self):
        return timezone.now() > self.expires_at


class UserPlan(BaseModel):
    class PlanType(BaseEnum):
        UPDATE = "update"
        RENEW = "renew"
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    plan = models.ForeignKey("admin_users.Subscription", on_delete=models.DO_NOTHING)
    type = models.CharField(null=True, choices=PlanType.choices())
    next_billing_date = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return f"{self.user.email}: {self.plan.plan}"


class Interest(BaseModel):
    name = models.CharField(max_length=64)

    def __str__(self) -> str:
        return self.name


class UserInterest(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    interest = models.ForeignKey(Interest, on_delete=models.CASCADE)

    def __str__(self) -> str:
        return f"{self.user} {self.interest}"


class Discovery(BaseModel):
    name = models.CharField(max_length=64)

    def __str__(self) -> str:
        return self.name


class CartItem(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    backlink = models.ForeignKey("backlinks.Backlink", on_delete=models.CASCADE, null=True)
    search_result = models.ForeignKey("backlinks.SearchResult", on_delete=models.CASCADE, null=True)

    def __str__(self) -> str:
        return f"{self.user.email}"


class Transaction(BaseModel):
    class PaymentMethodEnum(BaseEnum):
        STRIPE = "Stripe"
    
    class StatusEnum(BaseEnum):
        PAID = "paid"
        PENDING = "pending"

    class TypeEnum(BaseEnum):
        SENT = "sent"
        RECEIVED = "received"

    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    payment_method = models.CharField(max_length=32, default=PaymentMethodEnum.STRIPE.value, choices=PaymentMethodEnum.choices())
    status = models.CharField(max_length=32, choices=StatusEnum.choices(), default=StatusEnum.PAID.value)
    type = models.CharField(max_length=16, choices=TypeEnum.choices())
    invoice_url = models.URLField(null=True)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    order_id = models.CharField(unique=True, null=True)
    backlink = models.ForeignKey("backlinks.Backlink", on_delete=models.DO_NOTHING, null=True)

    def __str__(self) -> str:
        return f"{self.user.email} {self.amount}"