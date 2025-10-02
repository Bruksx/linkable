from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q, ExpressionWrapper, F, Value, CharField
from django.db.models.functions import Coalesce, Concat
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .permissions import IsLinkableAdmin
from accounts.models import User
from accounts.enums import TypeChoice
from accounts.serializers import AuthUserSerializer, ResourceSerializer
from . import serializers
from core.mixins import ValidateSerializerMixin
from django.core.mail import send_mail
from config import settings
from .models import Subscription, Resource
from authors.models import LinkICanBuild
from core.emails import send_passoword_reset_email
from .services import send_bulk_password_reset_emails
from django_q.tasks import async_task
from core.utils.helpers import get_ordering_from_request
from backlinks.models import RootDomain, Website
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django_q.tasks import async_task
from core.services.tasks.ai import scrape_urls
from core.services.ai import ai_crawler


class UserCounts(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, **args):
        all = User.objects.all().count()
        admins = User.objects.filter(type=TypeChoice.ADMIN.value).count()
        authors = User.objects.filter(type=TypeChoice.AUTHOR.value).count()
        users = User.objects.filter(type=TypeChoice.USER.value).count()
        return  Response({
            "all": all,
            "admins": admins,
            "authors": authors,
            "users": users,
        })


class UserList(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get_serializer(self, *args, **kwargs):
        if self.request.method == "POST":
            self.serializer_class = serializers.CreateUserSerializer
            return serializers.CreateUserSerializer
        return super().get_serializer(*args, **kwargs)

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "search", openapi.IN_QUERY, description="Search by first name, last name or email", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_type", openapi.IN_QUERY, description="Filter by user type (or 'all')", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_plan", openapi.IN_QUERY, description="Filter by user subscription uid", type=openapi.FORMAT_UUID
            ),
            openapi.Parameter(
                "filter_status", openapi.IN_QUERY, description="Filter by user is_suspeneded state", type=openapi.TYPE_STRING,
                enum=["active", "suspended"]
            ),
        ],
        responses={200: serializers.UserListSerializer(many=True)}
    )
    def get(self, request, *args, **kwargs):
        users = User.objects.order_by("updated_at")
        search = request.GET.get("search")
        type_ = request.GET.get("filter_type")
        filter_plan = request.GET.get("filter_plan")
        filter_status = request.GET.get("filter_status")
        if search:
            users = users.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search)
            )
        if type_ == "all":
            type_ = ""
        if type_:
            users = users.filter(
                type=type_,
            )
        if filter_plan:
            plan = get_object_or_404(Subscription, uid=filter_plan)
            users = users.filter(plan=plan)
        if filter_status:
            if filter_status == "active":
                users = users.filter(is_suspended=False)
            if filter_status == "suspended":
                users = users.filter(is_suspended=True)
        page = self.paginate_queryset(users)
        response = self.get_paginated_response(serializers.UserListSerializer(page, many=True).data)
        return response
    
    @swagger_auto_schema(
        request_body=serializers.CreateUserSerializer,
        responses={200: serializers.UserDetailSerializer}
    )
    def post(self, request, *args):
        data = self.validate_serializer(request)
        password = data.pop("password")
        if User.objects.filter(
            email=data["email"]
        ).exists():
            return Response({
                "details": "User with this email already exists"
            })
        user = User(
            **data
        )
        user.set_password(password)
        user.save()
        send_passoword_reset_email(user)
        return Response({
            "user": serializers.UserDetailSerializer(user).data
        })
    

class UserDetails(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get_serializer(self, *args, **kwargs):
        if self.request.method == "PATCH":
            self.serializer_class = serializers.UpdateUserSerializer
            return serializers.UpdateUserSerializer
        return super().get_serializer(*args, **kwargs)

    @swagger_auto_schema(
        responses={200: serializers.UserDetailSerializer}
    )
    def get(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        return Response({
            "user": serializers.UserDetailSerializer(user, context={"request": request}).data
        })
    
    @swagger_auto_schema(
        responses={200: serializers.UserDetailSerializer}
    )
    def delete(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        user.delete()
        return Response({
            "user": serializers.UserDetailSerializer(user, context={"request": request}).data
        })
    
    @swagger_auto_schema(
        request_body=serializers.UpdateUserSerializer,
        responses={200: serializers.UserDetailSerializer}
    )
    def patch(self, request, user_uid, **args):
        serializer = serializers.UpdateUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = get_object_or_404(User, uid=user_uid)
        for field in data:
            value = data.get(field)
            if field == "username":
                if value == "":
                    value = None
            if hasattr(user, field):
                setattr(user, field, value)
        user.save()
        return Response({
            "user": serializers.UserDetailSerializer(user, context={"request": request}).data
        })


class BulkDeleteUsers(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, *args):
        serializer = serializers.BulkDeleteUsersSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        users = User.objects.filter(uid__in=data["user_uids"])
        users.delete()
        return Response({})
        


class ChangeRole(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.ChangeRoleSerializer
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def patch(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        valid_data = self.validate_serializer(request)
        user.type = valid_data["role"]
        user.save()
        return Response({
            "user": serializers.UserDetailSerializer(user, context={"request": request}).data
        })


class BulkChangeRole(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.BulkChangeRoleSerializer
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request,  **args):
        serializer = serializers.BulkChangeRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        User.objects.filter(uid__in=data["user_uids"]).update(type=data["role"])
        return Response({
            "details": "updated"
        })


class SuspendUserToggle(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def patch(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        user.is_suspended = not user.is_suspended
        user.save()
        context = {"request": request}
        return Response({
            "user": serializers.UserDetailSerializer(user, context=context).data
        })


class BulkSuspendUser(APIView):
    serializer_class = serializers.BulkSuspendUserSerializer
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @swagger_auto_schema(
        request_body=serializers.BulkSuspendUserSerializer,
        responses={
            200: openapi.Response(
                description="Users suspension updated successfully",
                examples={
                    "application/json": {"details": "updated"}
                },
            ),
            400: "Validation Error",
        },
        operation_description="Suspend or unsuspend multiple users by their UIDs."
    )
    def post(self, request, **args):
        serializer = serializers.BulkSuspendUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        User.objects.filter(uid__in=data["user_uids"]).update(is_suspended=data["suspend"])
        return Response({
            "details": "updated"
        })


class LoginAsUser(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        return Response({
            "user": AuthUserSerializer(user).data
        })


class SendPasswordResetEmail(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, user_uid, **args):
        user = get_object_or_404(User, uid=user_uid)
        send_passoword_reset_email(user)
        return Response({
        })
    

class BulkSendPasswordResetEmail(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.BulkSendPasswordResetEmailsSerializer

    def post(self, request, *args, **kwargs):
        serializer = serializers.BulkSendPasswordResetEmailsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        users = User.objects.filter(uid__in=data["user_uids"])
        async_task(
            send_bulk_password_reset_emails(users)
        )
        return Response({
            "details": "success"
        })
    

class CreateSubscription(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.SubScriptionSerializer

    @transaction.atomic
    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        subscription = Subscription(
            created_by = request.user,
            **valid_data
        )
        subscription.infinite_websites = valid_data.get("infinite_websites", False)
        subscription.websites_per_month = valid_data.get("websites_per_month")
        subscription.save()
        subscription.create_product()
        return Response({
            "subscription": self.get_serializer(subscription).data
        })
    
    def get(self, request, **args):
        subscriptions = Subscription.objects.order_by("updated_at")
        page = self.paginate_queryset(subscriptions)
        response = self.get_paginated_response(self.serializer_class(page, many=True).data)
        return response

class SubscriptionDetails(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.SubScriptionSerializer

    def get(self, request, subscription_uid, **args):
        subscription = get_object_or_404(Subscription, uid=subscription_uid)
        return Response({
            "subscription": self.get_serializer(subscription).data
        })
    
    def put(self, request, subscription_uid, **args):
        valid_data = self.validate_serializer(request)
        subscription = get_object_or_404(Subscription, uid=subscription_uid)
        if valid_data.get("price_per_month"):
            if valid_data.get("price_per_month") != subscription.price_per_month:
                subscription.update_product(new_amount=valid_data["price_per_month"])
            else:
                subscription.update_product()
        else:
            subscription.update_product()
        for attr in dict(**valid_data):
            setattr(subscription, attr, dict(**valid_data).get(attr))
        subscription.save()
        return Response({
            "subscription": self.get_serializer(subscription).data
        })
    
    def delete(self, request, subscription_uid, **args):
        subscription = get_object_or_404(Subscription, uid=subscription_uid)
        subscription.delete()
        return Response({
            "subscription": self.get_serializer(subscription).data
        })


class AuthorSiteList(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, **args):
        filter_type = request.GET.get("filter_type", "all")
        filter_status = request.GET.get("filter_status")
        sort_dict = {
            "sort_status": "status",
            "sort_price": "price",
            "sort_type": "type",
            "sort_restrictions": "restrictions",
            "sort_author": "author__first_name",
        }
        orders = get_ordering_from_request(
            request=request,
            sort_dict=sort_dict,
            default_order=["-created_at"],
        )
        links = LinkICanBuild.objects.all().order_by(*orders)
        if filter_type == "all":
            links = links.filter(domain__root__is_blocked_for_authors=False)
        if filter_type == "blocked":
            links = links.filter(domain__root__is_blocked_for_authors=True)
        search = request.GET.get("search")
        filter_author = request.GET.get("filter_author")
        if search:
            links = links.filter(
                site__icontains=search
            )
        if filter_author:
            author = get_object_or_404(User, type=TypeChoice.AUTHOR.value, uid=filter_author)
            links = links.filter(author=author)
        if filter_status:
            if filter_status == LinkICanBuild.StatusEnum.BLOCKED.value:
                links = links.filter(domain__root__is_blocked_for_authors=True)
            else:
                links = links.filter(status=filter_status)
        page = self.paginate_queryset(links)
        data = serializers.AuthorSitesSerializer(page, many=True).data
        res = self.get_paginated_response(data)
        return res


class AuthorSiteCounts(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, *args, **kwargs):
        all = LinkICanBuild.objects.filter(domain__root__is_blocked_for_authors=False).count()
        blocked = LinkICanBuild.objects.filter(domain__root__is_blocked_for_authors=True).distinct("domain__root").count()
        return Response({
            "all": all,
            "blocked": blocked,
        })
    

class AuthorList(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, **args):
        authors = User.objects.filter(type=TypeChoice.AUTHOR.value)
        return Response({
            "authors": serializers.AuthorSerializer(authors, many=True).data
        })


class AcceptAuthorLink(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, **args):
        author_link_uids = request.data.get("author_link_uids", [])
        links = LinkICanBuild.objects.filter(uid__in=author_link_uids)
        links.update(status=LinkICanBuild.StatusEnum.ACCEPTED.value)
        return Response({
            "details": "accepted"
        })


class RejectAuthorLink(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, **args):
        author_link_uids = request.data.get("author_link_uids", [])
        links = LinkICanBuild.objects.filter(uid__in=author_link_uids)
        links.update(status=LinkICanBuild.StatusEnum.REJECTED.value)
        return Response({
            "details": "rejected"
        })


class BlockAuthorLink(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @transaction.atomic
    def post(self, request, **args):
        author_link_uids = request.data.get("author_link_uids", [])
        links = LinkICanBuild.objects.filter(uid__in=author_link_uids)
        links.update(status=LinkICanBuild.StatusEnum.REJECTED.value)
        for link in links.select_related("domain__root"):
            if link.domain and link.domain.root:
                link.domain.root.is_blocked_for_authors = True
                link.domain.root.save(update_fields=["is_blocked_for_authors"])
        return Response({
            "details": "blocked"
        })


class BlockedLinks(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, **args):
        search = request.GET.get("search")
        domains = RootDomain.objects.filter(is_blocked_for_authors=True)
        if search:
            domains = domains.filter(address__icontains=search)
        page = self.paginate_queryset(domains)
        data = serializers.RootDomainSerializer(page, many=True).data
        return self.get_paginated_response(data)


class UnBlockAuthorLink(APIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @transaction.atomic
    def post(self, request, **args):
        domain_uids = request.data.get("domain_uids", [])
        root_domains = RootDomain.objects.filter(uid__in=domain_uids)
        LinkICanBuild.objects.filter(domain__uid__in=domain_uids).update(status=LinkICanBuild.StatusEnum.PENDING.value)
        root_domains.update(is_blocked_for_authors=False)
        return Response({
            "details": "un-blocked"
        })


class ResourceViews(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = ResourceSerializer

    def get(self, request, *args, **kwargs):
        search = request.GET.get("search")
        resources = Resource.objects.all()
        if search:
            resources = resources.filter(
                Q(name__icontains=search) |
                Q(subtitle__icontains=search) |
                Q(link__icontains=search) |
                Q(description__icontains=search)
            )
        page = self.paginate_queryset(resources)
        data = ResourceSerializer(page, many=True).data
        return self.get_paginated_response(data)
    
    def post(self, request, *args, **kwargs):
        serializer = serializers.PutResourceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        resource = Resource(
            created_by=request.user,
            **data
        )
        resource.save()
        return Response(ResourceSerializer(resource).data)
    

class ResourceDetailViews(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.PatchResourceSerializer

    def patch(self, request, resource_uid, *args, **kwargs):
        resource = get_object_or_404(Resource, uid=resource_uid)
        serializer = serializers.PatchResourceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        for i in data:
            if hasattr(resource, i):
                setattr(resource, i, data.get(i))
        resource.save()
        return Response(ResourceSerializer(resource).data)
    
    def put(self, request, resource_uid, *args, **kwargs):
        resource = get_object_or_404(Resource, uid=resource_uid)
        serializer = serializers.PutResourceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        for i in data:
            if hasattr(resource, i):
                setattr(resource, i, data[i])
        resource.save()
        return Response(ResourceSerializer(resource).data)
    
    def delete(self, request, resource_uid, *args, **kwargs):
        resource = get_object_or_404(Resource, uid=resource_uid)
        resource.delete()
        return Response({})


class AuthorPlusViews(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @swagger_auto_schema(
        operation_description="List websites with author access, with optional filters for search and status.",
        manual_parameters=[
            openapi.Parameter(
                name="search",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                description="Search by user's first name, last name, or website URL"
            ),
            openapi.Parameter(
                name="status",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                description="Filter by author access status"
            ),
            openapi.Parameter(
                name="order_status",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,

            ),
            openapi.Parameter(
                name="order_fullname",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                name="order_email",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
            ),
            openapi.Parameter(
                name="order_date_requested",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
            ),
        ],
        responses={200: serializers.AuthorPlusSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        websites = Website.objects.exclude(author_access_state=Website.AuthorAccessEnum.NOT_REQUESTED.value)
        websites = websites.annotate(
            user__fullname=Concat(
                Coalesce(F("user__first_name"), Value("")),
                Value(" "),
                Coalesce(F("user__last_name"), Value("")),
                output_field=CharField()
            )
        )
        search = request.GET.get("search")
        filter_status = request.GET.get("status")
        if search:
            websites = websites.filter(
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search) |
                Q(url__icontains=search) 
            )
        if filter_status:
            websites = websites.filter(author_access_state=filter_status)
        sort_dict = {
            "status": "author_access_state",
            "fullname": "user__fullname",
            "email": "email",
            "date_requested": "author_access_request_timestamp",
        }
        ordering = get_ordering_from_request(
            sort_dict=sort_dict, 
            request=request, 
            default_order=["author_access_request_timestamp"]
        )
        websites = websites.order_by(*ordering)
        page = self.paginate_queryset(websites)
        data = serializers.AuthorPlusSerializer(page, many=True).data
        return self.get_paginated_response(data)


class EnableAuthorPlus(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @swagger_auto_schema(
        operation_description="Enable Author Plus access for a website.",
        responses={200: openapi.Response(
            description="Successfully enabled Author Plus access.",
            examples={"application/json": {"message": "enabled"}}
        )}
    )
    def post(self, request, website_uid, *args, **kwargs):
        website = get_object_or_404(Website, uid=website_uid)
        website.author_access_state = Website.AuthorAccessEnum.ENABLED.value
        website.save()
        return Response({"details": "enabled"})


class BulkEnableAuthorPlus(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateAurthorPlusSerializer

    @swagger_auto_schema(
        operation_description="Enable Author Plus access for a website.",
        responses={200: openapi.Response(
            description="Successfully enabled Author Plus access.",
            examples={"application/json": {"message": "enabled"}}
        )}
    )
    def post(self, request, *args, **kwargs):
        serializer = serializers.MutateAurthorPlusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        websites = Website.objects.filter(uid__in=serializer.validated_data["website_uids"])
        websites.update(author_access_state=Website.AuthorAccessEnum.ENABLED.value)
        return Response({"details": "enabled"})


class BulkMakeIneligibleAuthorPlus(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateAurthorPlusSerializer

    @swagger_auto_schema(
        operation_description="Disable Author Plus access for a website.",
        responses={200: openapi.Response(
            description="Successfully enabled Author Plus access.",
            examples={"application/json": {"message": "ineligible"}}
        )}
    )
    def post(self, request, *args, **kwargs):
        serializer = serializers.MutateAurthorPlusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        websites = Website.objects.filter(uid__in=serializer.validated_data["website_uids"])
        websites.update(author_access_state=Website.AuthorAccessEnum.INELIGIBLE.value)
        return Response({"details": "enabled"})


class MakeIneligibleAuthorPlus(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateAurthorPlusSerializer

    @swagger_auto_schema(
        operation_description="Mark a website as ineligible for Author Plus access.",
        responses={200: openapi.Response(
            description="Successfully marked website as ineligible.",
            examples={"application/json": {"details": "ineligible"}}
        )}
    )
    def post(self, request, website_uid, *args, **kwargs):
        website = get_object_or_404(Website, uid=website_uid)
        website.author_access_state = Website.AuthorAccessEnum.INELIGIBLE.value
        website.save()
        return Response({"message": "ineligible"})




class DomainViews(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @swagger_auto_schema(
        operation_description="Ordering fields Options: `status`, `permission`, `urls_crawled`, `completed_at`, `created_at`, `started_at`, `time_taken`",
        manual_parameters=[
            openapi.Parameter(
                "search", openapi.IN_QUERY, description="Search by root domain address", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_status", openapi.IN_QUERY, description="Filter by scrape status", type=openapi.TYPE_STRING,
                enum=RootDomain.ScrapeStatus.choice_values()
            ),
            openapi.Parameter(
                "filter_permission", openapi.IN_QUERY, description="Filter by permission", type=openapi.TYPE_STRING,
                enum=RootDomain.PermissionEnum.choice_values()
            ),
        ],
        responses={200: serializers.RootDomainAdminSerializer(many=True)}
)
    def get(self, request, *args, **kwargs):
        root_domains = RootDomain.objects.all()
        search = request.GET.get("search")
        filter_status = request.GET.get("filter_status")
        filter_permission = request.GET.get("filter_permission")
        if search:
            root_domains = root_domains.filter(address__icontains=search)
        
        if filter_status:
            root_domains = root_domains.filter(scrape_status=filter_status)

        if filter_permission:
            root_domains = root_domains.filter(permission=filter_permission)
        
        sort_dict = {
            "status": "scrape_status",
            "permission": "permission",
            "urls_crawled": "urls_crawled",
            "completed_at": "completed_at",
            "created_at": "created_at",
            "started_at": "started_at",
            "time_taken": "time_taken",
            "urls_found": "urls_found",
        }

        orders = get_ordering_from_request(
            sort_dict=sort_dict,
            request=request,
            default_order=["-updated_at"]
        )
        root_domains = root_domains.order_by(*orders)
        page = self.paginate_queryset(root_domains)
        data = serializers.RootDomainAdminSerializer(page, many=True).data
        return self.get_paginated_response(data)


class BlockDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, domain_uid, *args, **kwargs):
        root_domain = get_object_or_404(RootDomain, uid=domain_uid)
        root_domain.permission = RootDomain.PermissionEnum.BLOCKED.value
        root_domain.save()
        return Response({
            "message": "success"
        })


class BulkBlockDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateDomianSerializer

    def post(self, request,  *args, **kwargs):
        serializer = serializers.MutateDomianSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        root_domains = RootDomain.objects.filter(uid__in=serializer.validated_data["domain_uids"])
        root_domains.update(permission=RootDomain.PermissionEnum.BLOCKED.value)
        return Response({
            "message": "success"
        })


class UnBlockDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, domain_uid, *args, **kwargs):
        root_domain = get_object_or_404(RootDomain, uid=domain_uid)
        root_domain.permission = RootDomain.PermissionEnum.ALLOWED.value
        root_domain.save()
        return Response({
            "message": "success"
        })


class BulkUnBlockDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateDomianSerializer

    def post(self, request,  *args, **kwargs):
        serializer = serializers.MutateDomianSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        root_domains = RootDomain.objects.filter(uid__in=serializer.validated_data["domain_uids"])
        root_domains.update(permission=RootDomain.PermissionEnum.ALLOWED.value)
        return Response({
            "message": "success"
        })
    

class RecrawlDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, domain_uid, *args, **kwargs):
        root_domain = get_object_or_404(RootDomain, uid=domain_uid)
        try:
            r = ai_crawler.recrawl_domain([root_domain.address])
            r.raise_for_status()
            root_domain.scrape_status=RootDomain.ScrapeStatus.IN_QUEUE.value
            return Response({
                "message": "success"
            })
        except:
            return Response({
                "message": "some error occured"
            }, 400)


class BulkRecrawlDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateDomianSerializer

    def post(self, request,  *args, **kwargs):
        serializer = serializers.MutateDomianSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        root_domains = RootDomain.objects.filter(uid__in=serializer.validated_data["domain_uids"])
        urls = [i.address for i in root_domains]
        r = ai_crawler.recrawl_domain(urls)
        if str(r.status_code).startswith("2"):
            root_domains.update(scrape_status=RootDomain.ScrapeStatus.IN_QUEUE.value)
            return Response({
                "message": "success"
            })
        return Response({
            "message": "some error occured"
        }, 400)


class StopCrawlDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def post(self, request, domain_uid, *args, **kwargs):
        root_domain = get_object_or_404(RootDomain, uid=domain_uid)
        try:
            r = ai_crawler.stop_crawl([root_domain.address])
            r.raise_for_status()
            if r.status_code == 200:
                root_domain.scrape_status = RootDomain.ScrapeStatus.STOPPED.value
                root_domain.save()
            return Response({
                "message": "success"
            })
        except:
            return Response({
            "message": "some error occured"
        }, 400)


class BulkStopCrawlDomain(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]
    serializer_class = serializers.MutateDomianSerializer

    def post(self, request,  *args, **kwargs):
        serializer = serializers.MutateDomianSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        root_domains = RootDomain.objects.filter(uid__in=serializer.validated_data["domain_uids"])
        try:
            r = ai_crawler.stop_crawl([i.address for i in root_domains])
            r.raise_for_status()
            if r.status_code == 200:
                root_domains.update(scrape_status=RootDomain.ScrapeStatus.STOPPED.value)
            return Response({
                "message": "success"
            })
        except:
            return Response({
            "message": "some error occured"
        }, 400)
    

class UserSubscriptionDetails(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    @swagger_auto_schema(
        operation_summary="Get subscription details of a user",
        operation_description="Retrieves subscription details for the given user UID.",
        responses={200: serializers.SubScriptionDetailsSerializer}
    )
    def get(self, request, user_uid, *args, **kwargs):
        user = get_object_or_404(User, uid=user_uid)
        data = serializers.SubScriptionDetailsSerializer(user).data
        return Response(data)


class UserInvoiceHistory(GenericAPIView):
    permission_classes = [IsAuthenticated, IsLinkableAdmin]

    def get(self, request, user_uid, *args, **kwargs):
        user = get_object_or_404(User, uid=user_uid)
        invoices = user.stripe_list_invoice()
        return Response(invoices)
