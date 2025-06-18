from django.shortcuts import render
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from core.mixins import ValidateSerializerMixin
from . import serializers as author_serializers
from rest_framework.permissions import IsAuthenticated
from .permissions import IsAuthor, HasSetupPayouts
from .models import LinkICanBuild, WorkingLinkRequest
from core.utils.domain import get_domain
from django.shortcuts import get_object_or_404
from backlinks.models import Domain, Backlink, Comment
from backlinks.service import create_domain_and_root
from backlinks.enums import BacklinkStatus
from accounts.models import User
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone


BASE_AUTHOR_PERMISSIONS = [IsAuthenticated, IsAuthor]
COMPLETE_STRIPE_SETUP_PERMISSIONS = BASE_AUTHOR_PERMISSIONS + [HasSetupPayouts]


class LinksICanBuildView(GenericAPIView, ValidateSerializerMixin):
    serializer_class = author_serializers.AddLinkIcanBuildSerializer
    permission_classes = BASE_AUTHOR_PERMISSIONS


    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        created_links = []
        user: User = request.user
        """if not user.stripe_has_capabilities:
            return Response({
                "detail": "Please complete the Stripe payout setup before proceeding with this action"
            }, 403)"""
        for link in valid_data["links_i_can_build"]:
            existing_link = LinkICanBuild.objects.filter(author=request.user, site=link["site"]).exists()
            if existing_link:
                return Response({
                    "detail": "A link on this domain is already on your sites list"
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
        links_i_can_build = LinkICanBuild.objects.filter(author=request.user).order_by("-updated_at")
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
        link_requests = Backlink.objects.annotate(
            can_build=Exists(
                LinkICanBuild.objects.filter(
                    author=user, 
                    domain=OuterRef("search_result__domain")
                )
            ),
            in_progress=Exists(
                WorkingLinkRequest.objects.filter(
                    author=user,
                    type=WorkingLinkRequest.TypeEnum.ACCEPTED.value,
                    backlink__pk=OuterRef("pk"),
                )
            ),
            rejected=Exists(
                WorkingLinkRequest.objects.filter(
                    author=user,
                    type=WorkingLinkRequest.TypeEnum.REJECTED.value,
                    backlink__pk=OuterRef("pk"),
                )
            ),
            built=Exists(
                WorkingLinkRequest.objects.filter(
                    author=user,
                    type=WorkingLinkRequest.TypeEnum.BUILT.value,
                    backlink__pk=OuterRef("pk"),
                )
            ),
        ).filter(can_build=True).order_by("-updated_at")
        if not filter:
            link_requests = link_requests.filter(rejected=False)
        if filter == "In Progress":
            link_requests = link_requests.filter(in_progress=True)
        if filter == "Rejected":
            link_requests = link_requests.filter(rejected=True)
        if filter == "Built":
            link_requests = link_requests.filter(built=True)
        page = self.paginate_queryset(link_requests)
        user.last_viewed_link_request = timezone.now()
        user.save(update_fields=["last_viewed_link_request"])
        return self.get_paginated_response(author_serializers.LinkRequestSerializer(page, many=True, context={"request": request}).data)
    

class NewLinkRequestCount(GenericAPIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    def get(self, request, **args):
        user: User = request.user
        if user.last_viewed_link_request:
            link_requests = Backlink.objects.annotate(
                can_build=Exists(
                    LinkICanBuild.objects.filter(
                        author=user, domain=OuterRef("search_result__domain")
                    )
                )
            ).filter(can_build=True, created_at__gte=user.last_viewed_link_request).order_by("-updated_at")
            count = link_requests.count()
        else:
            count = 0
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
    def post(self, request, link_uid, **args):
        backlink = get_object_or_404(Backlink, uid=link_uid)
        link_i_can_build = LinkICanBuild.objects.filter(author=request.user, domain=backlink.search_result.domain).first()
        if not link_i_can_build:
            return Response({
                    "detail": "Not allowed"
            }, 403)
        if backlink.search_result.ai_search.source.user == request.user:
            return Response({
                    "detail": "Not allowed"
            }, 403)
        if backlink.accepted_by:
            if backlink.accepted_by == request.user:
                return Response({
                    "detail": "Backlink has been accepted by you"
                }, 403)
            else:
                return Response({
                    "detail": "Backlink has been accepted by another user"
                }, 403)
        working_link_request = WorkingLinkRequest.objects.filter(
            author=request.user,
            backlink=backlink,
        ).first()
        if working_link_request:
            if working_link_request.type == WorkingLinkRequest.TypeEnum.BUILT.value:
                return Response({
                        "detail": "Backlink has been built by you"
                    }, 403)
        backlink.accepted_by = request.user
        backlink.status = BacklinkStatus.IN_PROGRESS
        backlink.price = link_i_can_build.price
        backlink.save()
        if working_link_request:
            working_link_request.type = WorkingLinkRequest.TypeEnum.ACCEPTED.value
            working_link_request.save()
        else:
            working_link_request = WorkingLinkRequest(
                author=request.user,
                backlink=backlink,
                type=WorkingLinkRequest.TypeEnum.ACCEPTED.value,
            )
        comment = Comment(
            user=request.user,
            text="interested in this link opportunity",
            type=Comment.CommentTypeEnum.INTEREST.value,
            search_result=backlink.search_result,
        )
        comment.save()
        working_link_request.save()
        return Response({
            "detail": "accepted"
        })


class RejectLinkRequest(APIView):
    permission_classes = BASE_AUTHOR_PERMISSIONS

    @transaction.atomic()
    def post(self, request, link_uid, **args):
        backlink = get_object_or_404(Backlink, uid=link_uid)
        if backlink.search_result.ai_search.source.user == request.user:
            return Response({
                    "detail": "Not allowed"
            }, 403)
        if backlink.accepted_by:
            if backlink.accepted_by == request.user:
                if backlink.status == BacklinkStatus.BUILT.value:
                    return Response({
                        "detail": "You cannot reject a built backlink"
                    }, 403)
            else:
                return Response({
                    "detail": "Not allowed, Backlink has been accepted by another user"
                }, 403)
        working_link_request = WorkingLinkRequest(
            author=request.user,
            backlink=backlink,
            type=WorkingLinkRequest.TypeEnum.REJECTED.value,
        )
        working_link_request.save()
        if backlink.accepted_by == request.user:
            backlink.price = None
            backlink.accepted_by = None
            backlink.save()
        return Response({
            "detail": "rejected"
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