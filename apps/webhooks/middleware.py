import json
from django.utils.deprecation import MiddlewareMixin
from .models import WebhookRequest

class WebhookLoggingMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # Check if the request path matches a webhook endpoint
        if "/webhooks" in request.path or "/webhook" in request.path:  
            try:
                body = request.body.decode('utf-8')
                headers = dict(request.headers) 
                WebhookRequest.objects.create(
                    method=request.method,
                    headers=headers,
                    body=body
                )
            except Exception as e:
                print(f"Error saving webhook: {e}")

        return None  # Continue processing request
