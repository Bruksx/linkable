import json
from django.utils.deprecation import MiddlewareMixin
from .models import WebhookRequest
import re


WEBHOOK_PATHS = [
    "stripe",
    "stripe/connect",
    "ai/save-scrape-results",
    r"ai/search-result/([a-zA-Z0-9_-]+)/submit",
    r"ai/domain/([a-zA-Z0-9_-]+)/", 
]

class WebhookLoggingMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # Check if the request path matches a webhook endpoint
        for pattern in WEBHOOK_PATHS:
            if re.search(pattern, request.path):  
                try:
                    body = request.body.decode('utf-8')
                    headers = dict(request.headers) 
                    WebhookRequest.objects.create(
                        endpoint=request.path,
                        method=request.method,
                        headers=headers,
                        data=body
                    )
                    break
                except Exception as e:
                    print(f"Error saving webhook: {e}")

        return None 
