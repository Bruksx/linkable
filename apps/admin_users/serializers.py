from rest_framework import serializers
from accounts.models import User, UserPlan
from accounts.enums import TypeChoice
from accounts.serializers import SubScriptionSerializer, BasicUserSerializer
from backlinks.models import Backlink, RootDomain, Website
from authors.serializers import LinkICanBuildSerializer
from authors.models import WorkingLinkRequest, LinkICanBuild, RequestedLink
from .models import Subscription
from accounts.enums import TypeChoice
from drf_extra_fields.fields import Base64ImageField
from datetime import datetime
from django.utils import timezone
import pytz
from core.utils.helpers import format_datetime_to_iso_z
from rest_framework.fields import DateTimeField


class SubscriptionMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscription
        fields = ["uid", "plan"]


class SubScriptionDetailsSerializer(serializers.Serializer):
    uid = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    plan = serializers.SerializerMethodField()
    start_date = serializers.SerializerMethodField()
    next_billing_date = serializers.SerializerMethodField()
    stripe_customer_id = serializers.SerializerMethodField()

    def get_uid(self, obj: User):
        if obj.plan:
            return str(obj.plan.uid)
    
    def get_status(self, obj: User):
        return obj.plan_status
    
    def get_plan(self, obj: User):
        if obj.plan:
            return obj.plan.plan
    
    def get_start_date(self, obj: User):
        last_plan = UserPlan.objects.filter(user=obj).last()
        if last_plan:
            last_plan.refresh_from_db()
            return format_datetime_to_iso_z(last_plan.created_at)
    
    def get_next_billing_date(self, obj: User):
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
    
    def get_stripe_customer_id(self, obj:User):
        return obj.stripe_customer_id


class UserListSerializer(serializers.ModelSerializer):
    links_requested = serializers.SerializerMethodField()
    links_built = serializers.SerializerMethodField()
    plan = SubscriptionMiniSerializer()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add context to nested serializer if `plan` exists
        if hasattr(self, 'fields') and 'plan' in self.fields:
            self.fields['plan'].context.update(self.context)

    class Meta:
        model = User
        fields = [
            "uid", "created_at", "username", "email", "first_name", "last_name", "type", "is_suspended", "links_requested", "links_built", "last_login",
            "ip_address", "plan", "admin_notes",
        ]
    
    def get_links_requested(self, obj: User):
        return Backlink.objects.filter(user=obj).count()
    
    def get_links_built(self, obj: User):
        return WorkingLinkRequest.objects.filter(author=obj, type=WorkingLinkRequest.TypeEnum.BUILT.value).count()


class UserDetailSerializer(UserListSerializer):
    plan = SubScriptionSerializer()
    class Meta:
        model = User
        fields = [
            "uid", "created_at", "username", "email", "first_name", "last_name", "type", "is_suspended", "plan",
            "profile_picture","last_login", "links_requested", "links_built", "ip_address", "admin_notes"
        ]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add context to nested serializer if `plan` exists
        if hasattr(self, 'fields') and 'plan' in self.fields:
            self.fields['plan'].context.update(self.context)

class ChangeRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=TypeChoice.choices())


class SubScriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscription
        fields = [
            "uid", "plan", "price_per_month", "searches_per_month", "sites_on_linked_list", "infinite_websites", 
            "websites_per_month", "ai_anchor_per_month", "backlink_checks", "export_link_opportunities"
        ]

        extra_kwargs = {field: {"required": False} for field in fields}


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["uid", "first_name", "last_name", "email"]


class RelatedLinkSerializer(serializers.ModelSerializer):
    author = AuthorSerializer()
    class Meta:
        model = LinkICanBuild
        fields = ["uid", "site", "author", "price", "status"]


class AuthorSitesSerializer(LinkICanBuildSerializer):
    author = AuthorSerializer()
    status = serializers.SerializerMethodField()

    class Meta:
        model = LinkICanBuild
        fields = ["uid", "site", "price", "status", "type", "restrictions", "author"]
    
    def get_status(self, obj:LinkICanBuild):
        if obj.domain:
            if obj.domain.root:
                if obj.domain.root.is_blocked_for_authors:
                    return "Blocked"
        return obj.status
    


class CreateUserSerializer(serializers.ModelSerializer):
    email = serializers.CharField(required=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    type = serializers.ChoiceField(
        choices=TypeChoice.choices(),
    )
    label = "createUser"
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "password", "type"]


class UpdateUserSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(required=False)
    last_name = serializers.CharField(required=False)
    type = serializers.ChoiceField(
        choices=TypeChoice.choices(),
        required=False,
    )
    password = serializers.CharField(required=False)
    label = "UpdateUser"
    username = serializers.CharField(required=False, allow_blank=True)
    admin_notes = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "password", "type", "username", "admin_notes", "is_suspended"]


class BulkChangeRoleSerializer(serializers.Serializer):
    user_uids = serializers.ListField(child=serializers.UUIDField())
    role = serializers.ChoiceField(choices=TypeChoice.choices())


class BulkSuspendUserSerializer(serializers.Serializer):
    user_uids = serializers.ListField(child=serializers.UUIDField())
    suspend = serializers.BooleanField()


class BulkSendPasswordResetEmailsSerializer(serializers.Serializer):
    user_uids = serializers.ListField()


class BulkDeleteUsersSerializer(serializers.Serializer):
    user_uids = serializers.ListField()


class PatchResourceSerializer(serializers.Serializer):
    name = serializers.CharField(required=True)
    subtitle = serializers.CharField(required=False, allow_blank=True)
    link = serializers.URLField(required=False, allow_blank=True)
    image = Base64ImageField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True)


class PutResourceSerializer(serializers.Serializer):
    name = serializers.CharField(required=True)
    subtitle = serializers.CharField(required=True)
    link = serializers.URLField(required=False)
    image = Base64ImageField(required=False)
    description = serializers.CharField(required=False)


class RootDomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = RootDomain
        fields = ["uid", "address", "is_blocked_for_authors"]


class AuthorPlusSerializer(serializers.ModelSerializer):
    user = BasicUserSerializer()
    class Meta:
        model = Website
        fields = [
            "uid", "url", "author_access_state", "author_access_request_timestamp", "created_at", "user", "updated_at"
        ]


class RootDomainAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = RootDomain
        fields = [
            "uid", "address", "scrape_status", "permission", "urls_crawled", "started_at", "completed_at", 
            "time_taken", "created_at", "urls_found", "queue_type",
        ]


class MutateAurthorPlusSerializer(serializers.Serializer):
    website_uids = serializers.ListField(child=serializers.UUIDField())


class MutateDomianSerializer(serializers.Serializer):
    domain_uids = serializers.ListField(child=serializers.UUIDField())