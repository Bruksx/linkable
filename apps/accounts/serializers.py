from rest_framework import serializers
from .models import User, UserInterest, UserPlan, Transaction
from admin_users.models import Subscription, Support, SupportAttatchment, Resource
from drf_extra_fields.fields import Base64ImageField
from backlinks.models import UserSearch, UserBacklink, UserWebsite, UserAIAnchor, UserSite, Site, Website, Backlink
from core.serializers import NameUIDSerializer
from datetime import datetime, timedelta
from django.utils import timezone
import pytz
from rest_framework.fields import DateTimeField


class EmailInputSerializer(serializers.Serializer):
    email = serializers.CharField()
    first_name = serializers.CharField(required=False)


class CreateAccountSerializer(serializers.ModelSerializer):
    otp = serializers.CharField()
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    label = "CreateAccount"

    class Meta:
        model = User
        fields = ["first_name", "last_name", "otp", "email", "password"]


class UserPlanSerializer(serializers.ModelSerializer):
    websites_per_month = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            "uid", "price_per_month", "searches_per_month", "sites_on_linked_list", "backlink_checks", 
            "export_link_opportunities", "websites_per_month"
        ]
    
    def get_websites_per_month(self, obj: Subscription):
        if obj.infinite_websites:
            return "unlimited"
        return obj.websites_per_month
    

class AuthUserSerializer(serializers.ModelSerializer):
    role = NameUIDSerializer()
    token = serializers.SerializerMethodField()
    plan = UserPlanSerializer()
    available_searches = serializers.SerializerMethodField()
    available_backlinks = serializers.SerializerMethodField()
    is_onboarded = serializers.SerializerMethodField()
    available_websites = serializers.SerializerMethodField()
    available_anchors = serializers.SerializerMethodField()
    available_sites = serializers.SerializerMethodField()
    last_subscription_timestamp = serializers.SerializerMethodField()
    used_sites = serializers.SerializerMethodField()
    used_searches = serializers.SerializerMethodField()
    next_billing_cycle = serializers.SerializerMethodField()
    is_setup_stripe_payout = serializers.SerializerMethodField()
    used_websites = serializers.SerializerMethodField()
    used_backlink_checks = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "first_name", "last_name", "email", "role", "plan", "type", "stripe_customer_id", "profile_picture", 
            "available_searches", "available_backlinks", "available_websites", "available_sites", "available_anchors", 
            "token", "is_onboarded", "has_contacted_sales", "backlink_price", "last_subscription_timestamp", 
            "used_sites", "used_searches", "next_billing_cycle", "is_setup_stripe_payout", "used_websites",
            "used_backlink_checks",
        ]

    def get_token(self, obj):
        return obj.get_token()
    
    def get_available_searches(self, obj: User):
        return UserSearch.objects.filter(user=obj, ai_search=None).count()
    
    def get_available_backlinks(self, obj: User):
        return UserBacklink.objects.filter(user=obj, is_used=False).count()
    
    def get_is_onboarded(self, obj: User):
        interests = UserInterest.objects.filter(user=obj).exists()
        return bool(interests and obj.role and obj.discovery)
    
    def get_available_websites(self, obj: User):
        if obj.plan:
            if obj.plan.infinite_websites:
                return "unlimited"
            return UserWebsite.objects.filter(user=obj, is_used=False).count()
        else:
            return UserWebsite.objects.filter(user=obj, is_used=False).count()
    
    def get_available_anchors(self, obj: User):
        return UserAIAnchor.objects.filter(user=obj, is_used=False).count()
    
    def get_available_sites(self, obj: User):
        return UserSite.objects.filter(user=obj, site=None).count()
    
    def get_last_subscription_timestamp(self, obj: User):
        last_plan = UserPlan.objects.filter(user=obj).last()
        if last_plan:
            return last_plan.created_at.isoformat()
    
    def get_used_sites(self, obj: User):
        return Site.objects.filter(link_list__user=obj).count()
    
    def get_used_searches(self, obj: User):
        if obj.plan:
            last_plan = UserPlan.objects.filter(user=obj).last()
            used_searches = UserSearch.objects.filter(
                user=obj, is_used=True, 
                updated_at__gt=last_plan.created_at
            ).count()
            return used_searches
        return 0
    
    def get_next_billing_cycle(self, obj: User):
        last_plan = UserPlan.objects.filter(user=obj).last()
        if not last_plan:
            return None
        if last_plan.next_billing_date:
            return last_plan.next_billing_date.isoformat().replace('+00:00', 'Z')
        last_plan_date = last_plan.created_at
        next_month = last_plan_date.month + 1
        year = last_plan_date.year
        if next_month > 12:
            next_month = 1
            year += 1
        try:
            # Try same day next month
            next_month_date = datetime(
                year=year,
                month=next_month,
                day=last_plan_date.day,
                tzinfo=pytz.UTC
            )
        except ValueError:
            # If day doesn't exist (e.g., Feb 30), use the last valid day of the next month
            if next_month == 12:
                fallback_month, fallback_year = 1, year + 1
            else:
                fallback_month, fallback_year = next_month + 1, year
            
            next_month_date = datetime(
                year=fallback_year,
                month=fallback_month,
                day=1,
                tzinfo=pytz.UTC
            ) - timezone.timedelta(days=1)

        return DateTimeField().to_representation(next_month_date)
    
    def get_is_setup_stripe_payout(self, obj: User):
        return obj.stripe_has_capabilities
    
    def get_used_websites(self, obj: User):
        return Website.objects.filter(user=obj, is_removed=False).count()
    
    def get_used_backlink_checks(self, obj:User):
        return Backlink.objects.filter(user=obj).count()


class UserProfileSerializer(AuthUserSerializer):
    role = NameUIDSerializer()
    available_searches = serializers.SerializerMethodField()
    available_backlinks = serializers.SerializerMethodField()
    available_websites = serializers.SerializerMethodField()
    available_anchors = serializers.SerializerMethodField()
    available_sites = serializers.SerializerMethodField()
    is_onboarded = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            "first_name", "last_name", "email", "role", "type", "plan", "stripe_customer_id", "profile_picture", "available_searches",
            "available_backlinks", "available_websites", "available_anchors", "available_sites", "is_onboarded", "has_contacted_sales", "backlink_price",
            "last_subscription_timestamp", "used_sites", "used_searches", "next_billing_cycle", "is_setup_stripe_payout",
            "used_websites", "used_backlink_checks",
        ]
    
    def get_available_searches(self, obj: User):
        return UserSearch.objects.filter(user=obj, ai_search=None).count()
    
    def get_available_backlinks(self, obj: User):
        return UserBacklink.objects.filter(user=obj, is_used=False).count()
    
    def get_is_onboarded(self, obj: User):
        interests = UserInterest.objects.filter(user=obj).exists()
        return bool(interests and obj.role and obj.discovery)
    
    def get_available_websites(self, obj: User):
        if obj.plan:
            if obj.plan.infinite_websites:
                return "unlimited"
            return UserWebsite.objects.filter(user=obj, is_used=False).count()
        else:
            return UserWebsite.objects.filter(user=obj, is_used=False).count()
    
    def get_available_anchors(self, obj: User):
        return UserAIAnchor.objects.filter(user=obj, is_used=False).count()
    
    def get_available_sites(self, obj: User):
        return UserSite.objects.filter(user=obj, site=None).count()
    
    def get_last_subscription_timestamp(self, obj: User):
        last_plan = UserPlan.objects.filter(user=obj).last()
        if last_plan:
            return last_plan.created_at.isoformat()


class ResetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField()
    token = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()


class UpdateAccountSerializer(serializers.ModelSerializer):
    profile_picture = Base64ImageField(required=False)
    label = "UpdateAccount"
    class Meta:
        model = User
        fields = ["first_name", "last_name", "profile_picture"]


class UpdatePasswordSerializer(serializers.Serializer):
    password = serializers.CharField()
    new_password = serializers.CharField()


class UserDetailSerializer(serializers.ModelSerializer):
    plan = serializers.CharField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "profile_picture", "plan"]


class SubScriptionSerializer(serializers.ModelSerializer):
    is_active = serializers.SerializerMethodField()
    websites_per_month = serializers.SerializerMethodField()
    class Meta:
        model = Subscription
        fields = [
            "uid", "plan", "price_per_month", "searches_per_month", "sites_on_linked_list", "is_active", 
            "websites_per_month", "ai_anchor_per_month", "backlink_checks", "export_link_opportunities"
        ]
        ref_name = "AccountSubscription"
    
    def get_is_active(self, obj):
        user = self.context.get("request").user
        return user.plan == obj
    
    def get_websites_per_month(self, obj:Subscription):
        if obj.websites_per_month:
            return obj.websites_per_month
        else:
            return "unlimited"


class AttachPaymentMethodSerializer(serializers.Serializer):
    payment_method_id = serializers.CharField(required=True)


class OnboardingSerializer(serializers.Serializer):
    role_uid = serializers.UUIDField()
    discovery_uid = serializers.UUIDField()
    interests = serializers.ListField()


class SupportAttachmentSerializer(serializers.ModelSerializer):
    file = Base64ImageField()

    class Meta:
        model = SupportAttatchment
        fields = ["file"]


class CreateSupportSerializer(serializers.ModelSerializer):
    attachments = SupportAttachmentSerializer(many=True, required=False)
    class Meta:
        model = Support
        fields = ["subject", "body", "attachments"]


class ResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resource
        fields = ["uid", "name", "subtitle", "link", "image", "description"]


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields  = ["uid", "order_id", "status", "type", "invoice_url", "payment_method", "amount", "created_at"]


class BasicUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["uid", "email", "first_name", "last_name"]