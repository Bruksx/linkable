from datetime import timedelta
import math
import time

from .models import AISearch, Site, UserSearch, Domain, Backlink, RootDomain
from .enums import SearchStatus, BacklinkStatus
from core.services.ai import ai_crawler
from core.utils.domain import get_url_variants, get_root_domain
from accounts.models import User
from .service import check_user_backlinks, independent_headless_task

from django.utils import timezone
from django_q.tasks import async_task
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException, WebDriverException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import logging


logger = logging.getLogger(__name__)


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
    unscraped_sites = RootDomain.objects.filter(forwarded_for_scraping=False)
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
            for root_domain in sites:
                root_domain.forwarded_for_scraping = True
            Domain.objects.bulk_update(sites, ["forwarded_for_scraping", "scrape_status"])
    return f"forwarded {total} domains"


def update_backlink_states():
    users = User.objects.exclude(plan=None)
    for user in users:
        check_user_backlinks(user)


def check_non_live_backlinks():
    async_task(
        check_task, 
        q_options={
            "timeout": 60 * 20, 
            "max_attempts": 1
        }
    )


def check_task():
    backlinks = Backlink.objects.exclude(status=BacklinkStatus.LIVE.value).order_by("last_check")[:50]
    logger.debug(f"Checking {backlinks.count()} backlinks")

    options = webdriver.FirefoxOptions()
    options.add_argument("--headless")
    options.add_argument('--no-sandbox')
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    driver = webdriver.Firefox(options=options)

    try:
        for backlink in backlinks:
            if backlink.backlink_on and backlink.linking_to:
                backlink.last_check = timezone.now()
                try:
                    driver.get(backlink.backlink_on)
                    time.sleep(8)
                    page_source = driver.page_source
                    root_domain = get_root_domain(backlink.linking_to)
                    if root_domain in page_source:
                        logger.info(f"Found link variant '{backlink.backlink_on}'")
                        backlink.status = BacklinkStatus.LIVE.value
                        backlink.save()

                    else:
                        backlink.status = BacklinkStatus.LINK_NOT_FOUND.value
                        backlink.save()
                        logger.warning("❌ No backlink found on %s", backlink.backlink_on)

                except WebDriverException as e:
                    logger.error(f"Error loading {backlink.backlink_on}: Message:{e}")

    finally:
        driver.quit()