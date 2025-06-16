from datetime import timedelta

from .models import AISearch
from .enums import SearchStatus

from django.utils import timezone


def update_long_pending_searches():
    threshold = timezone.now() - timedelta(hours=1)
    searches = AISearch.objects.filter(status=SearchStatus.IN_PROGRESS.value, created_at__lte=threshold)
    searches.update(status=SearchStatus.FAILED.value)