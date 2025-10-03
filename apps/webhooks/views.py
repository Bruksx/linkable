from rest_framework.views import APIView
from core.services.stripe import stripe
from core.mixins import ValidateSerializerMixin
from core.utils.domain import get_domain, get_root_domain
from core.utils.helpers import patch_item
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from . import handlers
from backlinks.models import Site, Domain, AISearch, SearchResult, ResultSentence, RootDomain
from backlinks.enums import SearchStatus
from . import serializers
from django.shortcuts import get_object_or_404
from django.db import transaction
from dacite import from_dict
from backlinks.dataclasses import Data
from backlinks.service import create_domain_and_root
import logging

logger = logging.getLogger(__name__)


class StripeWebhook(APIView):
    permission_classes = []

    def post(self, request, format=None):
        event = None
        try:
            event = stripe.Event.construct_from(request.data, stripe.api_key)
            type = event.type
            description = event.data.object.get("description")
            metadata = event.data.object.get("metadata")
            if type == "charge.succeeded" and description == "Subscription update":
                handlers.handle_charge_succeeded(event.data.object)
            if type == "invoice.sent" and description == "Subscription update":
                handlers.handle_subscription_charge_failed()
            if type == "payment_intent.succeeded" and metadata.get("backlink_uid"):
                handlers.handle_payment_for_backlink(event.data.object, metadata)
            return Response({})
        except ValueError as e:
            pass
            return Response({}, 400)


class StripeConnectWebhook(APIView):
    permission_classes = []

    def post(self, request, format=None):
        event = None
        try:
            event = stripe.Event.construct_from(request.data, stripe.api_key)
            type = event.type
            if type == "account.updated":
                handlers.handle_account_update(event)
            if type == 'person.created':
                handlers.handle_person_created(event)
        
        except ValueError as e:
            print(e)
        return Response({})


class AIScrapedWebsites(GenericAPIView, ValidateSerializerMixin):
    permission_classes = []
    serializer_class = serializers.ReceiveScrapedWebsiteSerializer

    def post(self, request, format=None):
        valid_data = self.validate_serializer(request)
        sites = valid_data["sites"]
        for site in sites:
            root_domain = get_root_domain(site["domain"])
            domain = Domain.objects.filter(root__address=root_domain)
            if domain:
                domain.is_scraped=True,
                domain.status=Domain.StatusEnum.READY.value  if site["scraped"] else Domain.StatusEnum.FAILED.value,
                if domain.root:
                    domain.root.scrape_status = RootDomain.ScrapeStatus.COMPLETED.value if site["scraped"] else RootDomain.ScrapeStatus.FAILED.value
                
            Site.objects.filter(domain__address__iexact=site["domain"]).update(
                status=Site.StatusEnum.READY.value if site["scraped"] else Domain.StatusEnum.FAILED.value
            )
        return Response({   
        })


class SubmitAISearchResults(GenericAPIView, ValidateSerializerMixin): 
    permission_classes = []
    serializer_class = serializers.SubmitSearchResultsSerializer

    @transaction.atomic
    def post(self, request, ai_search_uid, format=None):
        ai_search = get_object_or_404(AISearch, uid=ai_search_uid)
        ai_search.results = request.data
        ai_search.save()
        serializer = serializers.SubmitSearchResultsSerializer(data=request.data)
        if not serializer.is_valid():
            ai_search.state = SearchStatus.FAILED.value
            ai_search.status = SearchStatus.FAILED.value
            ai_search.save()
            logger.debug(serializer.errors)
        serializer.is_valid(raise_exception=True)
        valid_data = serializer.validated_data
        data = from_dict(Data, valid_data)
        ai_search.results = valid_data["result"]
        ai_search.status = SearchStatus.BUILT.value
        ai_search.state = SearchStatus.BUILT.value
        ai_search.save()
        result_objs = []
        sentence_objs = []
        for result in data.result:
            site = None
            root_domain_address = get_root_domain(result.url)
            if ai_search.source:
                site = Site.objects.filter(link_list=ai_search.source, domain__root__address=root_domain_address).first()
            search_result = SearchResult(
                ai_search= ai_search, 
                url = result.url,
                site = site,
            )
            _, domain = create_domain_and_root(result.url)
            search_result.domain = domain
            result_objs.append(search_result)
            for sentence in result.sentences:
                sentence_instance = ResultSentence(
                    search_result = search_result,
                    highlight_link = sentence.highlight_link,
                    complete_sentence = sentence.complete_sentence,
                )
                sentence_objs.append(sentence_instance)
        SearchResult.objects.bulk_create(result_objs)
        ResultSentence.objects.bulk_create(sentence_objs)
        return Response({})


class UpdateRootDomain(GenericAPIView):
    serializer_class = serializers.UpdateRootDomainSerializer

    def patch(self, request, domain_address, **kwargs):
        root_domain = RootDomain.objects.filter(address=domain_address).first()
        if not root_domain:
            return Response({
                "message": "domain not found"
            }, 404)
        serializer = serializers.UpdateRootDomainSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data
        patch_item(root_domain, validated_data)
        root_domain.save()
        return Response(serializers.UpdateRootDomainSerializer(root_domain).data)
