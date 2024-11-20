from rest_framework.views import APIView


class StripeWebhook(APIView):
    permission_classes = []

    def post(self, request, format=None):
        pass