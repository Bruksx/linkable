from .models import WebhookRequest
from django.utils import timezone
from dateutil.relativedelta import relativedelta


def clear_webhook_requests():
    now = timezone.now()
    timestamp = now - relativedelta(months=3)
    WebhookRequest.global_objects.filter(created_at__lt=timestamp).delete()