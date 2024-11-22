from rest_framework.views import APIView
from core.services.stripe import stripe
from rest_framework.response import Response
from . import handlers


class StripeWebhook(APIView):
    permission_classes = []

    def post(self, request, format=None):
        event = None
        try:
            event = stripe.Event.construct_from(request.data, stripe.api_key)
            print(event.type, event.data.object.get("description"))
            if event.type == "charge.succeeded" and event.data.object.get("description") == "Subscription update":
                print("calling handler")
                handlers.handle_charge_succeeded(event.data.object)
            return Response({})
        except ValueError as e:
            print(e)
            return Response({}, 400)