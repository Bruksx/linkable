from rest_framework.views import APIView
from core.services.stripe import stripe
from core.mixins import ValidateSerializerMixin
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from . import handlers
from backlinks.models import Site, Domain
from . import serializers


class StripeWebhook(APIView):
    permission_classes = []

    def post(self, request, format=None):
        event = None
        try:
            event = stripe.Event.construct_from(request.data, stripe.api_key)
            type = event.type
            description = event.data.object.get("description")
            metadata = event.data.object.get("metadata")
            print(type)
            if type == "charge.succeeded" and description == "Subscription update":
                handlers.handle_charge_succeeded(event.data.object)
            if type == "invoice.sent" and description == "Subscription update":
                handlers.handle_subscription_charge_failed()
            if type == "payment_intent.succeeded" and metadata.get("backlink_uid"):
                handlers.handle_payment_for_backlink(event.data.object, metadata)
            return Response({})
        except ValueError as e:
            print(e)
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
            Domain.objects.filter(address=site["domain"]).update(
                is_scraped=True,
                status=Domain.StatusEnum.READY.value  if site["scraped"] else Domain.StatusEnum.FAILED.value
            )
            Site.objects.filter(domain__address=site["domain"]).update(
                status=Site.StatusEnum.READY.value if site["scraped"] else Domain.StatusEnum.FAILED.value
            )
        return Response({
            
        })