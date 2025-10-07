import uuid
from datetime import timedelta

from django.db import transaction
from django.db.models import (
    Q, F, Case, When, Value, Exists, OuterRef,
    CharField, IntegerField
)
from django.db.models.expressions import RawSQL
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django_q.tasks import async_task
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from chats.services import CommentService
from core.mixins import ValidateSerializerMixin
from core.pagination import MediumPagination
from core.emails import send_collaboration_email
from core.serializers import NameUIDSerializer
from core.services.tasks.ai import scrape_urls, fetch_search_results
from core.services.ai import ai_results_fetcher
from core.services.tasks.ai import scrape_urls, fetch_search_results
from core.tags import AI_SEARCH_TAG, WEBSITE_TAG
from backlinks.service import create_search_result_csv_response, update_site_statuses, check_user_backlinks, create_domain_and_root
from core.utils.domain import get_domain, get_root_domain
from core.utils.helpers import get_ordering_from_request
from core.utils.screenshot import save_screenshot

from . import serializers
from . import enums as backlink_enums
from .models import (
    Industry, Website, LinkList, Site, AISearch, Domain, SearchResult, UserWebsite,
    UserSearch, Backlink, UserSite, RootDomain, Folder, StarredSearch, Collaborator,
    AIUsage, Comment, Attachment, UserBacklink
)
from accounts.enums import PlanStatus
from accounts.models import CartItem, User, UserPlan
from authors.models import RequestedLink, LinkICanBuild
from notifications.services import NotificationService



class IndustryList(APIView):
    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def get(self, request, format=None):
        industries = Industry.objects.order_by("name")
        industry_jsons = NameUIDSerializer(industries, many=True).data
        return Response({
            "industries": industry_jsons
        })


class WebsiteStats(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def get(self, request, format=None):
        active = Website.objects.filter(user=request.user, is_removed=False).count()
        removed = Website.objects.filter(user=request.user, is_removed=True).count()
        return Response({
            "active": active,
            "removed": removed,
        })

class CreateWebsite(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.CreateWebsiteSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def get(self, request, **args):
        search = request.GET.get("search")
        type = request.GET.get("type", "active")
        if type == "active":
            websites = Website.objects.filter(user=request.user, is_removed=False)
        else:
            websites = Website.objects.filter(user=request.user, is_removed=True)
        if search:
            websites = websites.filter(
                Q(name__icontains=search) |Q(industry__name__icontains=search) | Q(company_name__icontains=search) | Q(url__icontains=search)
            )
        websites = websites.order_by("-updated_at")
        page = self.paginate_queryset(websites)
        return self.get_paginated_response(serializers.WebsiteSerializer(page, many=True).data)

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def post(self, request, **args):
        user: User = request.user
        valid_data = self.validate_serializer(request)

        if  user.plan_status != PlanStatus.ACTIVE.value:
            return Response({
            "details": "It looks like you currently have no active plan. Please update payment to enjoy more website additions."
        }, 403)

        active_sites = Website.objects.filter(user=user, is_removed=False)
        if user.plan.websites_per_month != None:
            if active_sites.count() >= user.plan.websites_per_month:
                return Response({
                "details": "It looks like you currently have no additional websites left on your current plan. Please upgrade to enjoy more website additions."
            }, 403)

        #industry = get_object_or_404(Industry, uid= valid_data.pop("industry_uid"))
        existing_website = Website.objects.filter(user=request.user, url=get_root_domain(valid_data["url"])).exists()
        if existing_website:
            return Response({
            "details": "Not Allowed! You have previously added this website"
        }, 403)
        website = Website(
            user=request.user,
            **valid_data,
            #industry=industry,
        )
        website.url = get_root_domain(valid_data["url"])
        website.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })
    
    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def delete(self, request, **args):
        website_uids = request.data.get("website_uids", [])
        Website.objects.filter(user=request.user, uid__in=website_uids).update(is_removed=True)
        return Response({
            "detail": "removed"
        })
    
    
class WebsiteDetails(GenericAPIView, ValidateSerializerMixin):
    serializer_class = serializers.UpdateWebsiteSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def get(self, request, website_uid, **args):
        website = Website.objects.filter(uid=website_uid).first()
        return Response({
            "website":serializers.WebsiteSerializer(website).data
        })

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def put(self, request, website_uid ,**args):
        valid_data = self.validate_serializer(request)
        #industry = get_object_or_404(Industry, uid= valid_data.pop("industry_uid"))
        website = Website.objects.filter(user=request.user, uid=website_uid).first()
        #website.industry = industry
        for attr in dict(**valid_data):
            setattr(website, attr, dict(**valid_data).get(attr))
        website.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })
    
    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    @transaction.atomic
    def delete(self, request, website_uid, *args):
        website = get_object_or_404(Website, uid=website_uid, user=request.user)
        website.is_removed = True
        website.save()
        website_slot = UserWebsite.objects.filter(website=website).first()
        if website_slot:
            website_slot.is_used = False
            website_slot.website = None
            website_slot.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })
    
    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def get_serializer(self, *args, **kwargs):
        if self.request.method == "get":
            return serializers.WebsiteSerializer
        return super().get_serializer(*args, **kwargs)


class PauseWebsite(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.PauseWebsiteSerializer

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    @transaction.atomic
    def post(self, request, website_uid, **args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        website = get_object_or_404(Website, uid=website_uid, user=user)
        website.is_removed = valid_data["is_removed"]
        if not website.is_removed:
            slots = user.plan.websites_per_month
            active_websites = Website.objects.filter(user=user, is_removed=False).count()
            if active_websites >= slots:
                return Response({
                    "details": "websites plan limit reached"
                }, 403)
        website.save()
        return Response({
            "details": "success"
        })
    

class ContactSales(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[WEBSITE_TAG],  
    )
    def post(self, request, website_uid ,**args):
        website = get_object_or_404(Website, user=request.user, uid=website_uid)
        website.state = backlink_enums.WebsiteState.PENDING.value
        website.save()
        return Response({
            "website": serializers.WebsiteSerializer(website).data
        })



class MyLinkedList(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.CreateLinkedListSerializer

    def get_serializer(self, *args, **kwargs):
        if self.request.method == "post":
            return serializers.CreateLinkedListSerializer
        return super().get_serializer(*args, **kwargs)

    @transaction.atomic
    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        link_list = LinkList(
            name=valid_data["name"],
            user=request.user
        )
        link_list.save()
        for site in valid_data.get("sites", []):
            _, domain = create_domain_and_root(site)
            site = Site(
                domain=domain,
                cost=site["cost"],
                link_list=link_list
            )
            site.save()
        return Response({
            "linked_list": serializers.LinkedListSerializer(link_list).data,
        })
    
    def get(self, request, **args):
        link_lists = LinkList.objects.filter(user=request.user).order_by("-created_at")
        page = self.paginate_queryset(link_lists)
        return self.get_paginated_response(serializers.LinkedListSerializer(page, many=True).data)


class MyLinkedListActions(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.CreateLinkedListSerializer

    def delete(self, request, link_list_uid: uuid.UUID , **args):
        link_list = get_object_or_404(LinkList, user=request.user, uid=link_list_uid)
        link_list.delete()
        return Response({
            "linked_list": serializers.LinkedListSerializer(link_list).data,
        })
    
    def get(self, request, link_list_uid: uuid.UUID , **args):
        link_list = get_object_or_404(LinkList, uid=link_list_uid)
        return Response({
            "linked_list": serializers.LinkedListSerializer(link_list).data,
        })
    
    @transaction.atomic
    def put(self, request, link_list_uid:uuid.UUID, **args):
        user: User = request.user
        link_list = get_object_or_404(LinkList, uid=link_list_uid, user=request.user)
        valid_data = self.validate_serializer(request)
        site_urls = [i["url"].lower() for i in valid_data.get("sites", [])]
        addresses = [get_domain(i) for i in site_urls]

        if not user.plan.sites_on_linked_list:
            return Response({
                "detail": f"not allowed, your plan does not support this feature",
            }, 400)

        if valid_data.get("sites"):
            old_sites = Site.objects.filter(domain__address__in=addresses, link_list=link_list)
            new_sites = len(valid_data["sites"]) - old_sites.count()
            site_slots = user.plan.sites_on_linked_list
            if old_sites.count() + new_sites > user.plan.sites_on_linked_list:
                return Response({
                "detail": f"Unable to add sites, you have {site_slots - old_sites.count()} sites left",
            }, 400)

        for attr in dict(**valid_data):
            setattr(link_list, attr, dict(**valid_data).get(attr))
        link_list.save()

        for s in valid_data.get("sites", []):
            root_domain_address = get_root_domain(s["url"].lower())
            _, domain = create_domain_and_root(root_domain_address)
            site, _ = Site.objects.get_or_create(link_list=link_list, domain=domain)
            site.url = s["url"].lower()
            site.cost= s.get("cost")
            site.link_list = link_list
            site.save()

        update_site_statuses(user)
        async_task(
            scrape_urls, 
            link_list_uid=str(link_list.uid),
            q_options={
                "retry": 60 * 10,
                "timeout": 60 * 5,
            }
        )
        return Response({
            "linked_list": serializers.LinkedListSerializer(link_list).data,
        })


class AISearchViews(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.CreateAISearchSerializer

    @swagger_auto_schema(
        request_body=serializers.CreateAISearchSerializer,
        responses={200: serializers.AISearchSerializer},
        tags=[AI_SEARCH_TAG]
    )
    @transaction.atomic()
    def post(self, request, **args):
        user: User = request.user
        available_search = user.available_searches
        if not available_search:
            return Response({
                "detail": "You have used up all searches, Upgrade plan"
            }, 403)
        valid_data = self.validate_serializer(request)
        source_uid = valid_data.pop("source_uid")
        source = None
        website = get_object_or_404(Website, uid=valid_data.pop("website_uid"))
        if source_uid:
            source = get_object_or_404(LinkList, uid=source_uid)
        if website.is_removed:
            return Response({
                "details": "Not allowed! You cannot start a search on a paused website"
            }, 403)
        ai_search = AISearch(
            user=request.user,
            website=website,
            source=source,
            **valid_data,
        )
        ai_search.save()
        collaborator = Collaborator(
            user=user,
            ai_search=ai_search,
            is_accepted=True,
            email=user.email,
            type=Collaborator.TypeEnum.OWNER.value,
        )
        collaborator.save()
        user_search = UserSearch.objects.create(
            user=request.user,
            ai_search=ai_search,
            is_used=True,
        )
        async_task(
            fetch_search_results, 
            search_uid=str(ai_search.uid),
            user_search=user_search,
            q_options={
                "retry": 60 * 6,
                "timeout": 60 * 5,
            }
        )
        async_task(save_screenshot, str(ai_search.uid))
        return Response({
            "ai_search": serializers.AISearchSerializer(ai_search, context={"request": request}).data
        })
    
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "search", openapi.IN_QUERY, description="Search phrase (matches page_url, website name, source name, keyword, or generated phrases)", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_website_uid", openapi.IN_QUERY, description="Filter by specific website UID", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_source_uid", openapi.IN_QUERY, description="Filter by specific source UID", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter_folder_uid", openapi.IN_QUERY, description="Filter by specific folder UID", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "website_uids", openapi.IN_QUERY, description="Comma-separated list of website UIDs", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "source_uids", openapi.IN_QUERY, description="Comma-separated list of source UIDs", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "collaborator_uids", openapi.IN_QUERY, description="Comma-separated list of collaborator UIDs", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "filter", openapi.IN_QUERY, description="One of: saved, hidden, or empty for default", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "status", openapi.IN_QUERY, description="One of: Starred, Not Starred", type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                "sort_by", openapi.IN_QUERY, description="One of: newest to oldest, oldest to newest, last modified", type=openapi.TYPE_STRING
            )
        ],
        responses={200: serializers.AISearchSerializer(many=True)},
        tags=[AI_SEARCH_TAG]
    )
    def get(self, request, **args):
        search = request.GET.get("search")
        filter_website_uid = request.GET.get("filter_website_uid")
        filter_source_uid = request.GET.get("filter_source_uid")
        filter_folder_uid = request.GET.get("filter_folder_uid")
        website_uids = request.GET.get("website_uids")
        source_uids = request.GET.get("source_uids")
        collaborator_uids = request.GET.get("collaborator_uids")
        if website_uids:
            website_uids = website_uids.split(",")
        if collaborator_uids:
            collaborator_uids = collaborator_uids.split(",")
        if source_uids:
            source_uids = source_uids.split(",")
        filter = request.GET.get("filter")
        status = request.GET.get("status")
        sort_by = request.GET.get("sort_by")

        ai_searches = AISearch.objects.order_by(
            "-updated_at"
        ).annotate(
            is_collaborator=Exists(Collaborator.objects.filter(user=request.user, ai_search__pk=OuterRef("pk")))
        )
        ai_searches = ai_searches.filter(
            Q(user=request.user) | 
            Q(is_collaborator=True)
        )
        ai_searches = ai_searches.filter(is_collaborator=True)
        query = """
            EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(generated_phrases) AS elem
                WHERE elem ILIKE %s
            )
        """
        if search:
            ai_searches = ai_searches.annotate(
                match=RawSQL(query, [f'%{search}%'])
            ).filter(
                Q(page_url__icontains=search) |
                Q(website__name__icontains=search) |
                Q(source__name__icontains=search) |
                Q(primary_keyword__icontains=search) |
                Q(match=True)
            )
        if filter_website_uid:
            website = get_object_or_404(Website, uid=filter_website_uid)
            ai_searches = ai_searches.filter(website=website)
        if filter_source_uid:
            source = get_object_or_404(LinkList, uid=filter_source_uid)
            ai_searches = ai_searches.filter(source=source)
        if filter_folder_uid:
            folder = get_object_or_404(Folder, uid=filter_folder_uid)
            ai_searches = ai_searches.filter(folder=folder)
        if website_uids:
            websites = Website.objects.filter(uid__in=website_uids)
            ai_searches = ai_searches.filter(website__in=websites)
        if source_uids:
            sources = LinkList.objects.filter(user=request.user, uid__in=source_uids)
            ai_searches = ai_searches.filter(source__in=sources)
        if collaborator_uids:
            collaborators = Collaborator.objects.filter(uid__in=collaborator_uids)
            users = [c.user for c in collaborators if c.user != None]
            emails = [c.email for c in collaborators if c.email != None]
            ai_searches = ai_searches.annotate(
                is_collaboration=Exists(
                    Collaborator.objects.filter(
                        Q(
                            Q(uid__in=collaborator_uids) |
                            Q(email__in=emails) |
                            Q(user__in=users)
                        ) & 
                        Q(ai_search__pk=OuterRef("pk"))
                    )
                )
            )
            ai_searches = ai_searches.filter(is_collaboration=True)

        if not filter:
            ai_searches = ai_searches.exclude(
                Q(state=backlink_enums.AISearchState.HIDDEN.value) | 
                Q(state=backlink_enums.AISearchState.SAVED.value)
            )
        if filter == "saved":
            ai_searches = ai_searches.filter(state=backlink_enums.AISearchState.SAVED.value)
        if filter == "hidden":
            ai_searches = ai_searches.filter(state=backlink_enums.AISearchState.HIDDEN.value)
        
        if status:
            ai_searches = ai_searches.annotate(
                is_starred=Exists(
                    StarredSearch.objects.filter(collaborator__user=request.user, ai_search__pk=OuterRef("pk"))
                )
            )
            if status == "Starred":
                ai_searches = ai_searches.filter(is_starred=True)
            if status == "Not Starred":
                ai_searches = ai_searches.filter(is_starred=False)

        if sort_by == "newest to oldest":
            ai_searches = ai_searches.order_by("-created_at")
        if sort_by == "oldest to newest":
            ai_searches = ai_searches.order_by("created_at")
        if sort_by == "last modified":
            ai_searches = ai_searches.order_by("-updated_at")

        page = self.paginate_queryset(ai_searches)
        context = {"request": request}
        return self.get_paginated_response(serializers.AISearchSerializer(page, many=True, context=context).data)


class AISearchStats(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def get(self, request, format=None):
        state = backlink_enums.AISearchState
        all = AISearch.objects.filter(website__user=request.user)
        saved = all.filter(state=state.SAVED.value)
        hidden = all.filter(state=state.HIDDEN.value)
        return Response({
            "all": all.count(),
            "saved": saved.count(),
            "hidden": hidden.count()
        })


class HideSearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, ai_search_uid, format=None):
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid, website__user=request.user)
        ai_search.state = backlink_enums.AISearchState.HIDDEN.value
        ai_search.save()
        context = {"request": request}
        return Response({
            "ai_search": serializers.AISearchSerializer(ai_search, context=context).data
        })


class BulkHideSearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, format=None):
        ai_search_uids = request.data.get("ai_search_uids", [])
        ai_searchs = AISearch.objects.filter(uid__in=ai_search_uids, website__user=request.user)
        ai_searchs.update(state=backlink_enums.AISearchState.HIDDEN.value)
        return Response({
            "detail": "success"
        })


class SaveSearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, ai_search_uid, format=None):
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid, user=request.user)
        ai_search.state = backlink_enums.AISearchState.SAVED.value
        ai_search.save()
        context = {"request": request}
        return Response({
            "ai_search": serializers.AISearchSerializer(ai_search, context=context).data
        })

class BulkSaveSearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, format=None):
        ai_search_uids = request.data.get("ai_search_uids", [])
        ai_searchs = AISearch.objects.filter(uid__in=ai_search_uids, website__user=request.user)
        ai_searchs.update(state=backlink_enums.AISearchState.SAVED.value)
        return Response({
            "detail": "success"
        })


class UndoSearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, format=None):
        ai_search_uids = request.data.get("ai_search_uids", [])
        ai_searches = AISearch.objects.filter(uid__in=ai_search_uids, user=request.user)
        ai_searches.update(state=None)
        return Response({
            "detail": "success"
        })


class StarSearch(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.MutateAISearchesSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, *args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        ai_searches = AISearch.objects.filter(user=user, uid__in=valid_data["ai_search_uids"])
        for ai_search in ai_searches:
            collaborator = Collaborator.objects.filter(user=user, ai_search=ai_search).first()
            starred_search = StarredSearch.objects.get_or_create(
                collaborator=collaborator,
                ai_search=ai_search
            )
        return Response({
            "detail": "success"
        })


class UnStarSearch(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.MutateAISearchesSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, *args):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        ai_searches = AISearch.objects.filter(user=user, uid__in=valid_data["ai_search_uids"])
        for ai_search in ai_searches:
            collaborator = Collaborator.objects.filter(user=user, ai_search=ai_search).first()
            StarredSearch.objects.filter(
                collaborator=collaborator,
                ai_search=ai_search
            ).delete()
        return Response({
            "detail": "success"
        })



class AISearchDetails(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AISearchFilterSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],
        operation_description="""
            Retrieve paginated AI search results with filtering, backlink annotations, and cart status.
            Ordering field. Options: `sort_anchor_text`, `sort_price`, `sort_type`. ASC for ascending, DESC for descending
        """,
        manual_parameters=[
            openapi.Parameter(
                name="type",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                enum=backlink_enums.SearchType.choice_values(),
                description="Filter by interest type"
            ),
            openapi.Parameter(
                name="backlink_filter",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                enum=backlink_enums.ExistingBacklinkTypes.choice_values(),
                description="Filter by existing backlink type"
            ),
            openapi.Parameter(
                name="shopping_cart",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                enum=backlink_enums.CartTypes.choice_values(),
                description="Filter by shopping cart status"
            ),
            openapi.Parameter(
                name="search",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                description="search; backlink_on, linking_to, anchor_text"
            ),
            openapi.Parameter(
                name="activity",
                in_=openapi.IN_QUERY,
                type=openapi.TYPE_STRING,
                enum=backlink_enums.SearchResultActivityEnum.choice_values(),
                description="Filter by activity"
            ),
        ],
        responses={200: serializers.ResultSerializer(many=True)}
    )
    def get(self, request, ai_search_uid ,**args):
        user: User = request.user
        valid_data = self.validate_serializer(request, attribute="GET")
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid)
        collaborator = Collaborator.objects.filter(user=request.user, ai_search=ai_search)
        if not collaborator.exists():
            return Response({
                "detail": "not allowed"
            }, 403)
        sort_dict = {
            "sort_anchor_text": "anchor_text",
            "sort_price": "site__cost",
            "sort_type": "site__link_list__link_type",
        }
        orders = get_ordering_from_request(
            request=request,
            sort_dict=sort_dict,
            default_order=["-created_at"]
        )
        results = SearchResult.objects.filter(
            ai_search=ai_search
        ).order_by(
            *orders
        ).prefetch_related("cartitem_set")

        results = results.annotate(
            same_domain=Exists(
                Backlink.objects.filter(
                    Q(user=user) &  
                    Q(Q(backlink_on_domain=OuterRef("domain")) | Q(search_result__domain=OuterRef("domain")) )
                )
            ),
            same_page=Exists(
                Backlink.objects.filter(
                    Q(user=user) &  
                    Q(backlink_on=OuterRef("url"))
                )
            ),
            has_comments=Exists(
                Comment.objects.filter(search_result__id=OuterRef("id"))
            )
        )

        type_ = valid_data.get("type")
        if type_ == backlink_enums.SearchType.INTERESTED.value:
            results = results.filter(is_interested=True)
        elif type_ == backlink_enums.SearchType.NOT_INTERESTED.value:
            results = results.filter(is_interested=False)
        elif type_ == backlink_enums.SearchType.OPPORTUNITIES.value:
            results = results.filter(is_interested=None)

        backlink_filter = request.GET.get("backlink_filter")
        if backlink_filter == backlink_enums.ExistingBacklinkTypes.BACKLINK_SAME_DOMAIN.value:
            results = results.filter(same_domain=True)
        if backlink_filter == backlink_enums.ExistingBacklinkTypes.BACKLINK_SAME_PAGE.value:
            results = results.filter(same_page=True)
        if backlink_filter == backlink_enums.ExistingBacklinkTypes.HIDE_SAME_DOMAIN.value:
            results = results.filter(same_domain=False)
        if backlink_filter == backlink_enums.ExistingBacklinkTypes.HIDE_SAME_PAGE.value:
            results = results.filter(same_page=False)

        shopping_cart = valid_data.get("shopping_cart")
        if shopping_cart == backlink_enums.CartTypes.IN_CART.value:
            results = results.annotate(
                in_cart=Exists(CartItem.objects.filter(
                    user=user,
                    search_result__pk=OuterRef("pk"),
                ))
            ).filter(
                in_cart=True
            )
        if shopping_cart == backlink_enums.CartTypes.HIDE_IN_CART.value:
            results = results.annotate(
                in_cart=Exists(CartItem.objects.filter(
                    user=user,
                    search_result__pk=OuterRef("pk"),
                ))
            ).filter(
                in_cart=False
            )
        
        search = request.GET.get("search")
        if search:
            results = results.filter(
                Q(url__icontains=search) |
                Q(your_link__icontains=search) |
                Q(anchor_text__icontains=search) 
            )
        
        activity = request.GET.get("activity")
        if activity == backlink_enums.SearchResultActivityEnum.EDITED_OPPORTUNITIES.value:
            results = results.filter(
                Q(anchor_text__isnull=False) | Q(directions__isnull=False)
            )
        
        if activity == backlink_enums.SearchResultActivityEnum.WITH_COMMENTS.value:
            results = results.filter(has_comments=True)
            
        results = results.prefetch_related("backlink_set")
        page = self.paginate_queryset(results)
        return  self.get_paginated_response(serializers.ResultSerializer(page, many=True).data)


class RetrieveAIsearch(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def get(self, request, ai_search_uid, **args):
        ai_search = AISearch.objects.filter(uid=ai_search_uid).first()
        collaborator = Collaborator.objects.filter(user=request.user, ai_search=ai_search)
        if not collaborator.exists():
            return Response({
                "detail": "not allowed"
            }, 403)
        context = {"request": request}
        return Response({
            "ai_search": serializers.AISearchSerializer(ai_search, context=context).data
        })


class RerunSearch(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, ai_search_uid, *args):
        user: User = request.user
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid)
        if ai_search.user != user:
            return Response({
                "details": f"Not allowed!"
            }, 403)
        if ai_search.website.is_removed:
            return Response({
                "details": f"Not allowed! You cannot run search on paused website; please un-pause website to continue this action"
            }, 400)
        last_search = UserSearch.objects.filter(ai_search=ai_search).last()
        last_search_timestamp = last_search.created_at

        sites = Site.objects.filter(
            created_at__gte=last_search_timestamp, 
            link_list=ai_search.source
        )

        search_result = SearchResult.objects.filter(ai_search=ai_search)
        if (not sites.exists()) and search_result.exists():
            return Response({
                "details": f"No new sites detected on your source: {ai_search.source.name}, please add new sites to rerun search"
            }, 400)
        ai_search.state = backlink_enums.SearchStatus.IN_PROGRESS.value
        ai_search.status = backlink_enums.SearchStatus.IN_PROGRESS.value
        ai_search.save()

        user_search = UserSearch.objects.create(
            user=user,
            ai_search=ai_search
        )
        async_task(
            fetch_search_results, 
            search_uid=str(ai_search.uid),
            user_search=user_search,
            is_rerun=True,
            q_options={
                "retry": 60 * 6,
                "timeout": 60 * 5,
            }
        )
        context = {"request": request}
        return Response({
            "ai_search": serializers.AISearchSerializer(ai_search, context=context).data
        })


class DeleteAISearch(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, *args):
        ai_search_uids = request.data["ai_search_uids"]
        ai_search = AISearch.objects.filter(user=request.user, uid__in=ai_search_uids)
        ai_search.delete()
        return Response({
                "detail": "deleted"
        })
    

class AddSearchResultToCart(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddToCartSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, search_result_uid ,**args):
        valid_data = self.validate_serializer(request)
        search_result = get_object_or_404(SearchResult, uid=search_result_uid, ai_search__source__user=request.user)
        search_result.anchor_text = valid_data.get("anchor_text")
        search_result.directions = valid_data.get("directions")
        search_result.save()
        CartItem.objects.get_or_create(user=request.user, search_result=search_result)
        return Response({
            "details": "Added to cart"
        })


class AddSearchResultToBacklinks(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddToCartSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    @transaction.atomic
    def post(self, request, search_result_uid ,**args):
        valid_data = self.validate_serializer(request)
        search_result = get_object_or_404(SearchResult, uid=search_result_uid, ai_search__source__user=request.user)
        search_result.anchor_text = valid_data.get("anchor_text")
        search_result.directions = valid_data.get("directions")
        search_result.your_link = valid_data.get("linking_to")
        search_result.save()
        if Backlink.objects.filter(search_result=search_result).exists():
            return Response({
            "details": "this item is already on your backlinks"
        }, 400)
        for attch in valid_data.get("attachments", []):
            attachment = Attachment(
                image=attch
            )
            attachment.save()
        _, domain = create_domain_and_root(search_result.url)
        backlink = Backlink.objects.create(
            user=request.user,
            search_result=search_result,
            anchor_text=valid_data.get("anchor_text"),
            directions = valid_data.get("directions"),
            backlink_on=search_result.url,
            linking_to=valid_data.get("linking_to"),
            order_id=Backlink.get_new_order_id(),
            backlink_on_domain=domain
        )
        CommentService.create_new_backlink_comment(backlink)
        return Response({
            "details": "added to backlinks"
        })


class SendRequestToAuthor(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": "not allowed"
            }, 403)
        root_url = get_root_domain(search_result.url)
        link_i_can_build = LinkICanBuild.objects.filter(
            domain__root__address=root_url,
            status=LinkICanBuild.StatusEnum.ACCEPTED.value
        ).exclude(author=user).order_by("created_at").first()
        if not link_i_can_build:
            return Response({
                "details": "no authors available for this link"
            }, 400)
        requested_link, created = RequestedLink.objects.get_or_create(
            search_result=search_result,
            link_i_can_build=link_i_can_build
        )
        if not created:
            requested_link.delete()
        action = "sent" if created else "deleted"
        return Response({
            "details": f"request {action} successfully"
        })

        


class AddSearchResultsToCart(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddManyToCartSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    @transaction.atomic
    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        search_result_uids = valid_data["search_result_uids"]
        search_results = SearchResult.objects.filter(uid__in=search_result_uids, ai_search__source__user=request.user)
        search_results.update(
            anchor_text=valid_data.get("anchor_text"),
            directions=valid_data.get("directions")
        )
        for i in search_results:
            CartItem.objects.get_or_create(user=request.user, search_result=i)
        return Response({
            "details": "Added to cart"
        })


class SearchResultInterested(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UpdateSearchResultsSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request,**args):
        valid_data = self.validate_serializer(request)
        search_result_uids = valid_data.get("search_result_uids")
        search_results = SearchResult.objects.filter(uid__in=search_result_uids, ai_search__source__user=request.user)
        search_results.update(is_interested=True)
        return Response({
            "details": "Success"
        })


class SearchResultNotInterested(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UpdateSearchResultsSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        search_result_uids = valid_data.get("search_result_uids")
        search_results = SearchResult.objects.filter(uid__in=search_result_uids, ai_search__source__user=request.user)
        search_results.update(is_interested=False)
        return Response({
            "details": "Success"
        })


class SearchResultOpportunity(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UpdateSearchResultsSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, **args):
        valid_data = self.validate_serializer(request)
        search_result_uids = valid_data.get("search_result_uids")
        search_results = SearchResult.objects.filter(uid__in=search_result_uids, ai_search__source__user=request.user)
        search_results.update(is_interested=None)
        return Response({
            "details": "Success"
        })


class MoveAllToInterested(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": "Not allowed"
            }, 403)
        root_domain = get_root_domain(search_result.url)
        related_results = SearchResult.objects.filter(url__icontains=root_domain)
        related_results.update(is_interested=True)
        return Response({
            "details": "updated"
        })


class MoveAllToNotInterested(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],  
    )
    def post(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": "Not allowed"
            }, 403)
        root_domain = get_root_domain(search_result.url)
        related_results = SearchResult.objects.filter(url__icontains=root_domain)
        related_results.update(is_interested=False)
        return Response({
            "details": "updated"
        })


class SearchResultViews(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.PutUpdateSearchResultSerializer

    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],
        operation_summary="Update a Search Result (Full)",
        request_body=serializers.PutUpdateSearchResultSerializer,
        responses={200: serializers.ResultSerializer}
    )
    @transaction.atomic
    def put(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        serializer = serializers.PutUpdateSearchResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        your_link_domain = get_root_domain(data["your_link"])
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": f"Not allowed!"
            }, 403)
        website = Website.objects.filter(user=user, url__iexact=your_link_domain).first()

        if not website:
            return Response({
                "details": f"Not allowed! {your_link_domain} is not on your website list"
            }, 403)
        search_result.website = website

        for key in data:
            if hasattr(search_result, key):
                setattr(search_result, key, data.get(key))

        search_result.save()

        for attch in data.get("attachments", []):
            attachment = Attachment(
                search_result=search_result,
                image = attch
            )
            attachment.save()
        if search_result.ai_search.user != user:
            return Response({
                "details": "Not allowed"
            }, 403)
        return Response(serializers.ResultSerializer(search_result).data)
    
    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],
        operation_summary="Update a Search Result (Partial)",
        request_body=serializers.PatchUpdateSearchResultSerializer,
        responses={200: serializers.ResultSerializer}
    )
    @transaction.atomic
    def patch(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        serializer = serializers.PatchUpdateSearchResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        your_link_domain = get_root_domain(data["your_link"])
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": f"Not allowed!"
            }, 403)
        website = Website.objects.filter(user=user, url__iexact=your_link_domain).first()

        if not website:
            return Response({
                "details": f"Not allowed! {your_link_domain} is not on your website list"
            }, 403)
        search_result.website = website

        for key in data:
            if hasattr(search_result, key):
                setattr(search_result, key, data.get(key))
        search_result.save()

        for attch in data.get("attachments", []):
            attachment = Attachment(
                search_result=search_result,
                image = attch
            )
            attachment.save()
        if search_result.ai_search.user != user:
            return Response({
                "details": "Not allowed"
            }, 403)
        return Response(serializers.ResultSerializer(search_result).data)
    
    @swagger_auto_schema(
        tags=[AI_SEARCH_TAG],
        operation_summary="Retrieve a Search Result",
        responses={200: serializers.ResultSerializer}
    )
    def get(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        search_result = SearchResult.objects.filter(uid=search_result_uid).annotate(
            same_domain=Exists(
                Backlink.objects.filter(
                    Q(user=user) &  
                    Q(Q(backlink_on_domain=OuterRef("domain")) | Q(search_result__domain=OuterRef("domain")) )
                )
            ),
            same_page=Exists(
                Backlink.objects.filter(
                    Q(user=user) &  
                    Q(backlink_on=OuterRef("url"))
                )
            ),
            has_comments=Exists(
                Comment.objects.filter(search_result__id=OuterRef("id"))
            )
        ).first()
        if not search_result:
            return Response({
                "details": "Search result not found"
            }, 404)
        collaborator = Collaborator.objects.filter(user=user, ai_search=search_result.ai_search).exists()
        if not collaborator:
            return Response({
                "details": "Not allowed"
            }, 403)
        data = serializers.ResultSerializer(search_result).data
        return Response(data)


class DeleteSearchResultAttachments(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "attachment_uids": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Items(type=openapi.TYPE_STRING),
                    description="List of attachment UIDs to delete"
                )
            },
            required=["attachment_uids"],
            example={
                "attachment_uids": ["uid1", "uid2", "uid3"]
            }
        ),
        responses={200: serializers.ResultSerializer},
        tags=[AI_SEARCH_TAG]
    )
    def post(self, request, search_result_uid, *args, **kwargs):
        user: User = request.user
        search_result = get_object_or_404(SearchResult, uid=search_result_uid)
        if search_result.ai_search.user != user:
            return Response({
                "details": f"Not allowed!"
            }, 403)
        attachments = Attachment.objects.filter(uid__in=request.data.get("attachment_uids", []))
        attachments.delete()
        return Response(serializers.ResultSerializer(search_result).data)


class AISearchResultsStats(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                "ai_search_uid",
                openapi.IN_PATH,
                description="UID of the AI Search",
                type=openapi.TYPE_STRING,
                required=True
            )
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "opportunities": openapi.Schema(type=openapi.TYPE_INTEGER, description="Count of opportunities"),
                    "interested": openapi.Schema(type=openapi.TYPE_INTEGER, description="Count of interested results"),
                    "not_interested": openapi.Schema(type=openapi.TYPE_INTEGER, description="Count of not interested results"),
                },
                example={
                    "opportunities": 5,
                    "interested": 8,
                    "not_interested": 12
                }
            )
        },
        tags=[AI_SEARCH_TAG]
    )
    def get(self, request, ai_search_uid ,**args):
        ai_search = get_object_or_404(AISearch, source__user=request.user, uid=ai_search_uid)
        results = SearchResult.objects.filter(ai_search=ai_search).order_by("-created_at")
        intersted = results.filter(is_interested=True).count()
        not_interested = results.filter(is_interested=False).count()
        opportunities = results.filter(is_interested=None).count()
        return  Response({
            "opportunities": opportunities,
            "interested": intersted,
            "not_interested": not_interested,
        })


class MySites(GenericAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = MediumPagination

    def get(self, request, **args):
        sites = Site.objects.filter(link_list__user=request.user).select_related("link_list")
        search = request.GET.get("search")
        link_list_uid = request.GET.get("filter_link_list_uid")
        filter_status = request.GET.get("filter_status")
        pending_statuses = [RootDomain.ScrapeStatus.IN_PROGRESS.value, RootDomain.ScrapeStatus.IN_QUEUE.value]
        failed_statuses = [RootDomain.ScrapeStatus.FAILED.value, RootDomain.ScrapeStatus.STOPPED.value]
        sites = sites.annotate(
            computed_status=Case(
                When(domain__root__scrape_status=RootDomain.ScrapeStatus.COMPLETED.value, then=Value("Ready")),
                When(domain__root__scrape_status__in=pending_statuses, then=Value("Pending")),
                When(domain__root__scrape_status__in=failed_statuses, then=Value("Failed")),
                When(is_active=False, then=Value("Plan Limit Reached")),
                default=Value("Pending"),
                output_field=CharField()
            )
        )
        if search:
            sites = sites.filter(Q(url__icontains=search) | Q(link_list__name__icontains=search))
        if link_list_uid:
            link_list = get_object_or_404(LinkList, uid=link_list_uid)
            if link_list:
                sites = sites.filter(link_list=link_list)
        if filter_status:
            sites = sites.filter(computed_status=filter_status)
        sort_dict = {
            "sort_link_list": "link_list__name",
            "sort_status": "computed_status",
            "sort_cost": "cost",
            "sort_restrictions": "link_list__restriction_text"
        }
        orders = get_ordering_from_request(
            request=request,
            sort_dict=sort_dict,
            default_order=["-updated_at"]
        )
        sites = sites.order_by(*orders)
        page = self.paginate_queryset(sites)
        return self.get_paginated_response(serializers.SiteDetailSerializer(page, many=True).data)


class MySiteDetails(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, site_uid, **args):
        site = get_object_or_404(Site, link_list__user=request.user, uid=site_uid)
        site.delete()
        return Response({
        })


class DeleteSites(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, **args):
        site_uids = request.data.get("site_uids", [])
        sites = Site.objects.filter(link_list__user=request.user, uid__in=site_uids)
        sites.delete()

        return Response({
            "detail": "deleted"
        })


class BacklinkViews(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, **args):
        sort_dict = {
            "sort_status": "status",
            "sort_price": "price"
        }
        orders = get_ordering_from_request(
            request=request,
            sort_dict=sort_dict,
            default_order=["-updated_at"]
        )
        backlinks = Backlink.objects.filter(user=request.user).order_by(*orders)
        search = request.GET.get("search")
        filter_website_uid = request.GET.get("filter_website_uid")
        filter_status = request.GET.get("filter_status")
        if search:
            backlinks = backlinks.filter(
                Q(search_result__anchor_text__icontains=search) |
                Q(backlink_on__icontains=search) |
                Q(linking_to__icontains=search)
            )
        if filter_website_uid:
            website = get_object_or_404(Website, uid=filter_website_uid)
            root_domain = get_root_domain(website.url)
            backlinks = backlinks.filter(
                Q(search_result__ai_search__website=website) |
                Q(linking_to__icontains=root_domain)
            )
        if filter_status:
            backlinks = backlinks.filter(status=filter_status)
        page = self.paginate_queryset(backlinks)
        return self.get_paginated_response(serializers.BacklinkSerializer(page, many=True).data)
    
    #@transaction.atomic()
    def post(self, request, *args, **kwargs):
        user: User = request.user
        serializer = serializers.CreateBacklinkListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        available_checks = user.available_backlink_checks
        if not user.plan.backlink_checks:
            return  Response({
            "details": "your subscription plan does not support this feature"
        }, 400)

        if available_checks <= 0:
            return  Response({
                "details": "You have no available backlink checks"
            }, 400)

        if available_checks < len(data["backlinks"]):
            return  Response({
                "details": "You have do not have the required backlink checks to perform this action"
            }, 400)

        backlinks = []
        for obj in data["backlinks"]:
            root_domain = get_root_domain(obj["linking_to"])
            if not Website.objects.filter(url__icontains=root_domain).exists():
                return Response({
                    "details": f"{root_domain}: You can only add backlinks for websites listed in My Websites." 
                }, 403)
            _, domain = create_domain_and_root(obj["backlink_on"])
            backlink = Backlink(
                user=request.user,
                backlink_on = obj["backlink_on"],
                backlink_on_domain=domain,
                linking_to = obj["linking_to"],
                anchor_text = obj["anchor_text"],
                price = obj.get("price"),
                order_id=Backlink.get_new_order_id(),
            )
            backlinks.append(backlink)
            
        created_backlinks = Backlink.objects.bulk_create(backlinks)
        for backlink in created_backlinks:
            CommentService.create_new_backlink_comment(backlink)
        async_task(
            check_user_backlinks, 
            user, 
            backlinks=created_backlinks,
        )
        #check_user_backlinks(user, created_backlinks)
        #check_user_backlinks(user, backlinks=created_backlinks)
        return Response({
            "backlink": serializers.BacklinkSerializer(created_backlinks, many=True).data
        })


class DeleteBacklinks(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.DeleteBacklinkSerializer

    def post(self, request, *agrs, **kwargs):
        serializer = serializers.DeleteBacklinkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        Backlink.objects.filter(uid__in=data["backlink_uids"], user=request.user).delete()
        return Response({})



class GenerateCheckOutUrl(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, backlink_uid, **args):
        backlink = get_object_or_404(Backlink, user=request.user, uid=backlink_uid)
        if backlink.status != backlink_enums.BacklinkStatus.BUILT.value:
           return Response({
                "detail": "Cannot proceed to payment until backlink is built"
            }) 
        session = backlink.create_checkout_session()
        return Response({
            "url": session["url"]
        })


class ExportAISearchToCSV(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, ai_search_uid, *args):
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid)
        file = create_search_result_csv_response(ai_search)
        return FileResponse(file, as_attachment=True, filename=f"{ai_search.primary_keyword}.csv")
    

class FolderViews(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.FolderSerializer

    def post(self, request, *args):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        folder = Folder(name=valid_data["name"], user=user)
        folder.save()
        return Response({
            "folder": serializers.FolderSerializer(folder).data
        })
    
    def get(self, request, *args):
        user: User = request.user
        folders = Folder.objects.filter(user=user)
        folder_jsons = serializers.FolderSerializer(folders, many=True).data
        return Response({
            "folders": folder_jsons
        })
    

class DeleteFolder(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.DeleteFolderSerializer

    def post(self, request, *args):
        valid_data = self.validate_serializer(request)
        Folder.objects.filter(user=request.user, uid__in=valid_data["folder_uids"]).delete()
        return Response({
            "detail": "deleted"
        })


class AddToFolder(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.FolderContentSerializer

    def post(self, request, folder_uid, *args):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        folder = get_object_or_404(Folder, user=user, uid=folder_uid)
        AISearch.objects.filter(user=user, uid__in=valid_data["ai_search_uids"]).update(folder=folder)
        return Response({
            "detail": "added"
        })


class RemoveFromFolder(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.FolderContentSerializer

    def post(self, request, folder_uid, *args):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        folder = get_object_or_404(Folder, user=user, uid=folder_uid)
        AISearch.objects.filter(user=user, uid__in=valid_data["ai_search_uids"], folder=folder).update(folder=None)
        return Response({
            "detail": "removed"
        })


class CollaboratorList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args):
        user: User = request.user
        collaborators = Collaborator.objects.all()
        collaborators = collaborators.annotate(
            distinct_user=F("user")
        )
        collaborators = collaborators.annotate(
            is_team_member=Exists(Collaborator.objects.filter(user=user, ai_search=OuterRef("ai_search")))
        )
        collaborators = collaborators.annotate(
            priority=Case(
                When(user__id=user.id, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        collaborators = collaborators.filter(
            is_team_member=True
        ).order_by(
            "priority", "distinct_user"
        ).distinct(
            "priority", "distinct_user"
        )
        return Response({
            "collaborators": serializers.CollaboratorSerializer(collaborators, many=True).data
        })


class CollaboratorWebsites(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user: User = request.user
        websites = Website.objects.all()
        websites = websites.annotate(
            is_collaborator=Exists(
                Collaborator.objects.filter(
                    user=user,
                    ai_search__website=OuterRef("pk")
                )
            )
        ).filter(is_collaborator=True)
        return Response({
            "websites": serializers.WebsiteMiniSerializer(websites, many=True).data
        })
        


class AddCollaborator(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddCollabouratorSerializer

    def post(self, request, ai_search_uid):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        ai_search = get_object_or_404(AISearch, user=user, uid=ai_search_uid)
        invited_user = User.objects.filter(email=valid_data["email"]).first()
        collaborator, _ = Collaborator.objects.get_or_create(
            email=valid_data["email"],
            ai_search=ai_search,
            type=Collaborator.TypeEnum.COLLABORATOR.value,
            user=invited_user,
        )
        collaborator.user = User.objects.filter(email=valid_data["email"]).first()
        collaborator.save()
        send_collaboration_email(collaborator)
        NotificationService.create_collaboration_notification(collaborator)
        return Response({
            "detail": "added"
        })


class RemoveCollaborator(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddCollabouratorSerializer

    def post(self, request, ai_search_uid):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        ai_search = get_object_or_404(AISearch, user=user, uid=ai_search_uid)
        collaborator= get_object_or_404(
            Collaborator, 
            email=valid_data["email"],
            ai_search=ai_search
        )
        if collaborator.user == user:
            return Response({
                "detail": "not allowed"
            }, 403)
        collaborator.delete()
        return Response({
            "detail": "removed"
        })





class GenerateSeedKeys(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.GeneratePhraseSerializer

    def post(self, request, format=None):
        valid_data = self.validate_serializer(request)
        user: User = request.user
        last_24_hours = timezone.now() - timedelta(days=1)
        used = AIUsage.objects.filter(user=user, created_at__gte=last_24_hours).count()
        if used > 30:
            last_use = AIUsage.objects.filter(user=user).last()
            return Response({
                "detail": "not allowed!"
            }, 403)
        try:
            res = ai_results_fetcher.generate_seed_keys(
                valid_data["primary_keyword"],
                str(user.uid),
                valid_data["landing_page"],
            )
            return Response(res.json())
        except Exception as e:
            print(e)
            return Response({
                "details": "Service not available"
            }, 400)


class CommentViews(GenericAPIView, ValidateSerializerMixin):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.CreateCommentSerializer

    @transaction.atomic
    def post(self, request, result_uid, format=None):
        user: User = request.user
        valid_data = self.validate_serializer(request)
        search_result = get_object_or_404(SearchResult, uid=result_uid)
        collaborator = Collaborator.objects.filter(ai_search=search_result.ai_search, user=user).first()
        if not collaborator:
            return Response({
                "detail": "not allowed! You are not a collaborator"
            }, 403)
        comment = Comment(
            user=user,
            text=valid_data["text"],
            type=Comment.CommentTypeEnum.TEXT.value,
            search_result=search_result,
        )
        comment.save()
        for attch in valid_data["attachments"]:
            attachment = Attachment(
                comment=comment,
                image=attch,
            )
            attachment.save()
        return Response({
                "detail": "comment sent!"
        })
    
    def get(self, request, result_uid, format=None):
        user: User = request.user
        search_result = get_object_or_404(SearchResult, uid=result_uid)
        collaborator = Collaborator.objects.filter(ai_search=search_result.ai_search, user=user).first()
        if not collaborator:
            return Response({
                "detail": "not allowed! You are not a collaborator"
            }, 403)
        comments = Comment.objects.filter(search_result=search_result).order_by("-created_at")
        page = self.paginate_queryset(comments)
        comments_json = serializers.CommentSerializer(page, many=True).data
        response = self.get_paginated_response(comments_json)
        return response


class AddScreenShots(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.AddScreenshotsSerializer

    def post(self, request, *args, **kwargs):
        user: User = request.user
        serializer = serializers.AddScreenshotsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        search_result_uid = data.get("search_result_uid")
        backlink_uid = data.get("backlink_uid")
        backlink = None
        search_result = None
        if search_result_uid:
            search_result = get_object_or_404(SearchResult, uid=search_result_uid)
            if search_result.ai_search.user != user:
                return Response({
                    "details": "Not allowed!"
                }, 403)
        if backlink_uid:
            backlink = get_object_or_404(Backlink, uid=backlink_uid)
            if backlink.user != user:
                return Response({
                    "details": "Not allowed!"
                }, 403)
        for img in data["screenshots"]:
            attachment = Attachment(
                backlink=backlink,
                search_result=search_result,
                image=img,
            )
            attachment.save()
        return Response({
            "details": "uploaded successfully"
        })


class RequestAuthorAccessForWebsite(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, website_uid, *args, **kwargs):
        user: User = request.user
        website = get_object_or_404(Website, uid=website_uid)
        if website.user != user:
            return Response({
                "details": "not allowed"
            }, 403)
        if website.is_removed:
            return Response({
                "details": "not allowed!"
            }, 403)
        if website.author_access_state == Website.AuthorAccessEnum.ENABLED.value:
            return Response({
                "details": "this website is already enabled!"
            }, 400)
        website.author_access_state = Website.AuthorAccessEnum.PENDING.value
        website.author_access_request_timestamp = timezone.now()
        website.save()
        return Response({
            "details": "success"
        })


class RemoveSelf(GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, ai_search_uid, *args, **kwargs):
        user: User = request.user
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid)
        if ai_search.user == user:
            return Response({
                "details": "not allowed!"
            }, 403)
        collaborator = Collaborator.objects.filter(ai_search=ai_search, user=user).first()
        if not collaborator:
            return Response({
                "details": "you are not a collaborator on this search"
            }, 403)
        collaborator.delete()
        return Response({
            "details": "removed!"
        })