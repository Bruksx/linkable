from datetime import timedelta
import math

from .models import AISearch, Site, UserSearch, Domain, Backlink
from .enums import SearchStatus, BacklinkStatus
from core.services.ai import ai_crawler
from accounts.models import User
from .service import check_user_backlinks, independent_headless_task

from django.utils import timezone
from django_q.tasks import async_task


def update_long_pending_searches():
    threshold = timezone.now() - timedelta(hours=1)
    searches = AISearch.objects.filter(status=SearchStatus.IN_PROGRESS.value, created_at__lte=threshold)
    searches.update(status=SearchStatus.FAILED.value)
    for i in searches:
        user_search = UserSearch.objects.filter(ai_search=i).last()
        user_search.is_used = False
        user_search.save()


def forward_domains_for_scraping():
    batch_size=300
    unscraped_sites = Domain.objects.filter(forwarded_for_scraping=False)
    total = unscraped_sites.count()
    if total == 0:
        return

    batch_count = math.ceil(total / batch_size)

    for i in range(batch_count):
        start = i * batch_size
        end = start + batch_size
        sites = list(unscraped_sites[start:end])
        urls = [site.address for site in sites]

        try:
            response = ai_crawler.crawl_sites(urls)
        except Exception as e:
            # Optionally log error
            print(f"Batch {i+1} failed: {e}")
            continue

        if response.status_code == 200:
            for site in sites:
                site.forwarded_for_scraping = True
                site.status = Domain.StatusEnum.PENDING.value
            Domain.objects.bulk_update(sites, ["forwarded_for_scraping", "status"])


def update_backlink_states():
    users = User.objects.exclude(plan=None)
    for user in users:
        check_user_backlinks(user)


def check_non_live_backlinks():
    backlinks = Backlink.objects.filter(status=BacklinkStatus.LINK_NOT_FOUND.value).order_by("check_count")[:200]
    for backlink in backlinks:
        async_task(
            independent_headless_task,
            backlink,
            q_options={
                "timeout": 60 * 1,
                "retries": 0,
            }
        )