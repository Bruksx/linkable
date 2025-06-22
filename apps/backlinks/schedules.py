from datetime import timedelta
import math

from .models import AISearch, Site, UserSearch
from .enums import SearchStatus
from core.services.ai import ai_crawler

from django.utils import timezone


def update_long_pending_searches():
    threshold = timezone.now() - timedelta(hours=1)
    searches = AISearch.objects.filter(status=SearchStatus.IN_PROGRESS.value, created_at__lte=threshold)
    searches.update(status=SearchStatus.FAILED.value)
    for i in searches:
        user_search = UserSearch.objects.filter(ai_search=i).last()
        user_search.is_used = False
        user_search.save()


def update_pending_sites():
    pending_sites = Site.objects.filter(status=Site.StatusEnum.PENDING).order_by("updated_at")
    batch_size = 500
    site_count = pending_sites.count()
    batch_count = math.ceil(site_count/batch_size)
    for i in range(batch_count):
        start = i + (batch_count - 1)
        end = start + batch_count
        sites = pending_sites[start: end]
        urls = [i.url for i in sites]
        ai_crawler.crawl_sites(urls)
        for s in sites:
            s.updated_at = timezone.now()
            s.save()