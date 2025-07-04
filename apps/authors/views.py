from django.shortcuts import render
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from core.mixins import ValidateSerializerMixin
from core.utils.domain import get_root_domain
from . import serializers as author_serializers
from rest_framework.permissions import IsAuthenticated
from .permissions import IsAuthor, HasSetupPayouts
from .models import LinkICanBuild, WorkingLinkRequest, RequestedLink
from core.utils.domain import get_domain
from core.utils.helpers import get_ordering_from_request
from django.shortcuts import get_object_or_404
from backlinks.models import Domain, Backlink, Comment, Collaborator, RootDomain
from backlinks.service import create_domain_and_root
from backlinks.enums import BacklinkStatus
from accounts.models import User
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from chats.services import CommentService


BASE_AUTHOR_PERMISSIONS = [IsAuthenticated, IsAuthor]
COMPLETE_STRIPE_SETUP_PERMISSIONS = BASE_AUTHOR_PERMISSIONS + [HasSetupPayouts]


class LinksICanBuildView(GenericAPIView, ValidateSerializerMixin):
    serializer_class = author_serializers.AddLinkIcanBuildSerializer
    permission_classes = BASE_AUTHOR_PERMISSIONS


    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        created_links = []
        user: User = request.user
        for link in valid_data["links_i_can_build"]:
            domain_url = get_root_domain(link["site"])
            if RootDomain.objects.filter(address=domain_url, is_blocked_for_authors=True).exists():
                return Response({
                    "detail": f"Not allowed! {domain_url}"
                }, 400)
            existing_link = LinkICanBuild.objects.filter(author=request.user, site=link["site"], domain__root__address=domain_url).first()
            if existing_link:
                return Response({
                    "detail": f"{existing_link.domain.address} A link on this domain is already on your sites list"
                }, 400)
            _, domain = create_domain_and_root(link["site"])
            link_i_can_build = LinkICanBuild(
                author = user,
                site = link["site"],
                domain = domain,
                type = valid_data["type"],
                restrictions = valid_data["restrictions"],
                price = link["price"],
            )
            link_i_can_build.save()
            created_links.append(link_i_can_build)
        return Response(author_serializers.LinkICanBuildSerializer(created_links, many=True).data)
    
    def get(self, request, **args):
        sort_dict = {
            "sort_state": "state",
            "sort_price": "price",
            "sort_type": "type",
            "sort_restrictions": "restrictions",
        }
        orders = get_ordering_from_request(
            request=request,
            sort_dict=sort_dict,
            default_order=["-updated_at"],
        )
        filter_status = request.GET.get("filter_status")
        if orders:
            links_i_can_build = LinkICanBuild.objects.filter(author=request.user).order_by(*orders)
        else:
            links_i_can_build = LinkICanBuild.objects.filter(author=request.user).order_by("-updated_at")
        if filter_status:
            links_i_can_build = links_i_can_build.filter(status=filter_status)
        search = request.GET.get("search")
        if search:
            links_i_can_build = links_i_can_build.filter(site__icontains=search)
        page = self.paginate_queryset(links_i_can_build)
        return self.get_paginated_response(author_serializers.LinkICanBuildSerializer(page, many=True).data)


class LinksICanBuildDetailView(GenericAPIView, ValidateSerializerMixin):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def get(self, request, link_uid, **args):
        link_i_can_build = get_object_or_404(LinkICanBuild, uid=link_uid, author=request.user)
        return Response({
            "link_i_can_build": author_serializers.LinkICanBuildSerializer(link_i_can_build).data
        })
    
    def delete(self, request, link_uid, **args):
        link_i_can_build = get_object_or_404(LinkICanBuild, uid=link_uid, author=request.user)
        link_i_can_build.delete()
        return Response({})


class DeleteLinkICanBuild(GenericAPIView, ValidateSerializerMixin):
    permission_classes = BASE_AUTHOR_PERMISSIONS
    serializer_class = author_serializers.BulkSelectLinkICanBuildSerializer

    def post(self, request, *args):
        user = request.user
        valid_data = self.validate_serializer(request)
        links = LinkICanBuild.objects.filter(author=user, uid__in=valid_data["links_i_can_build"])
        links.delete()
        return Response({})


class UpdateLinksIcanBuild(GenericAPIView, ValidateSerializerMixin):
    permission_classes = BASE_AUTHOR_PERMISSIONS
    serializer_class = author_serializers.BulkUpdateLinkICanBuildSerializer

    def patch(self, request, *args):
        user = request.user
        valid_data = self.validate_serializer(request)
        uids = [i["uid"] for i in valid_data["links_i_can_build"]]
        links = LinkICanBuild.objects.filter(author=user, uid__in=uids)
        for link in links:
            price = None
            for i in valid_data["links_i_can_build"]:
                if i["uid"] == link.uid:
                    price = i.get("price")
            link.price = price
        LinkICanBuild.objects.bulk_update(links, fields=["price"])
        return Response({
            "details": "Updated"
        })

class LinkRequests(GenericAPIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def get(self, request, **args):
        user: User = request.user
        filter = request.GET.get("filter")
        orders = ["-updated_at"]
        sort_dict = {
            "sort_state": "state",
            "sort_price": "link_i_can_buil__price",
            "sort_type": "link_i_can_build__type",
        }
        filtered_orders = get_ordering_from_request(
            sort_dict=sort_dict,
            request=request,
            default_order=["-updated_at"]
        )
        if filtered_orders:
            orders = filtered_orders
        link_requests = RequestedLink.objects.filter(link_i_can_build__author=user).order_by(*orders)
        filter_choices = [i[0] for i in RequestedLink.StateEnum.choices()]
        if filter not in filter_choices:
            return Response({
                "details": f"invalid filter: {filter}"
            })
        if filter:
            link_requests  = link_requests.filter(state=filter)
        link_requests.update(is_new=False)
        page = self.paginate_queryset(link_requests)
        user.last_viewed_link_request = timezone.now()
        user.save(update_fields=["last_viewed_link_request"])
        context = {"request": request}
        return self.get_paginated_response(author_serializers.LinkRequestSerializer(page, many=True, context=context).data)
    

class NewLinkRequestCount(GenericAPIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def get(self, request, **args):
        user: User = request.user
        count = RequestedLink.objects.filter(link_i_can_build__author=user, is_new=True).count()
        return Response({
            "count": count
        })


class SetupPayout(GenericAPIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def post(self, request, **args):
        user: User = request.user
        if not user.stripe_account_id or not user.stripe_person_created:
            user.create_stripe_account()
            link = user.get_stripe_onboarding_link()
            return Response({
                "onboarding_url": link
            })
        return Response({
                "detail": "A stripe account is already linked"
            }, 400)
    

class StripeLogin(APIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def post(self, request, **args):
        user: User = request.user
        if not user.stripe_account_id or not user.stripe_person_created:
            user.create_stripe_account()
            link = user.get_stripe_onboarding_link()
            return Response({
                "login_url": link
            })
        if user.stripe_person_created:
            login_url = user.create_stripe_login_link()
        else:
            login_url = user.get_stripe_onboarding_link()
        return Response({
            "login_url": login_url,
        })


class AcceptLinkRequest(APIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    @transaction.atomic()
    def post(self, request, link_request_uid, **args):
        user: User = request.user
        link_request = get_object_or_404(RequestedLink, uid=link_request_uid)
        if link_request.link_i_can_build.author != user:
            return Response({
                "detail": "Not allowed"
            }, 403)
        
        if link_request.state != RequestedLink.StateEnum.REQUESTED.value:
            return Response({
                "detail": f"Not allowed! this link request has been {link_request.state}"
            }, 403)
        link_request.state = RequestedLink.StateEnum.ACCEPTED.value
        link_request.date_accepted = timezone.now()
        link_request.save()
        CommentService.create_accepted_comment(user, link_request.search_result)
        Collaborator.objects.create(
            user=user,
            ai_search=link_request.search_result.ai_search,
            email=user.email,
            type=Collaborator.TypeEnum.AUTHOR_PLUS.value
        )
        return Response({
            "detail": "Accepted"
        })


class RejectLinkRequest(APIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    @transaction.atomic()
    def post(self, request, link_request_uid, **args):
        serializer = author_serializers.RejectLinkRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        valid_data = serializer.validated_data
        user: User = request.user
        link_request = get_object_or_404(RequestedLink, uid=link_request_uid)
        if link_request.link_i_can_build.author != user:
            return Response({
                "detail": "Not allowed"
            }, 403)
        
        if link_request.state != RequestedLink.StateEnum.REQUESTED.value:
            return Response({
                "detail": f"Not allowed! this link request has been {link_request.state}"
            }, 403)
        link_request.state = RequestedLink.StateEnum.DECLINED.value
        link_request.decline_reason = valid_data.get("reason")
        link_request.save()
        return Response({
            "detail": "Accepted"
        })


class MarkLinkRequestAsBuilt(APIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    @transaction.atomic()
    def post(self, request, link_uid, **args):
        backlink = get_object_or_404(Backlink, uid=link_uid)
        if backlink.search_result.ai_search.source.user == request.user:
            return Response({
                    "detail": "Not allowed"
            }, 403)
        if not backlink.accepted_by:
            return Response({
                    "detail": "not allowed"
                }, 403)
        else:
            if not backlink.accepted_by == request.user:
                return Response({
                    "detail": "not allowed"
                }, 403)
        working_link_request = WorkingLinkRequest.objects.filter(author=request.user, backlink=backlink).first()
        working_link_request.type = WorkingLinkRequest.TypeEnum.BUILT.value
        working_link_request.date_built = timezone.now()
        working_link_request.save()
        backlink.status = BacklinkStatus.BUILT.value
        backlink.save()
        return Response({
            "detail": "built"
        })