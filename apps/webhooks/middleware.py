import json
import logging
import re
from django.utils.deprecation import MiddlewareMixin
from .models import WebhookRequest

logger = logging.getLogger(__name__)

WEBHOOK_PATHS = [
    r"^/webhooks/stripe/?$",
    r"^/webhooks/stripe/connect/?$",
    r"^/webhooks/ai/save-scrape-results/?$",
    r"^/webhooks/ai/search-result/[a-zA-Z0-9_-]+/submit/?$",
    r"^/webhooks/ai/domain/([a-zA-Z0-9.-]+)/?$",
]


class WebhookLoggingMiddleware(MiddlewareMixin):
    def process_request(self, request):
        for pattern in WEBHOOK_PATHS:
            if re.match(pattern, request.path):
                try:
                    try:
                        body = json.loads(request.body.decode("utf-8"))
                    except Exception:
                        body = request.body.decode("utf-8", errors="ignore")

                    headers = {k: v for k, v in request.headers.items()}

                    WebhookRequest.objects.create(
                        endpoint=request.path,
                        method=request.method,
                        headers=headers,
                        data=body,
                    )
                except Exception as e:
                    logger.exception(f"Error saving webhook for {request.path}: {e}")
                break

        return None
