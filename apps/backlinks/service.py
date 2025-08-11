from .models import (
    AISearch, SearchResult, ResultSentence, Site, Website, Domain, RootDomain, Backlink, UserBacklinkCheck
)
from .enums import BacklinkStatus
import csv
import io
from django.http import HttpResponse
from django.db.models import F
from accounts.models import User, Subscription, UserPlan
from core.utils.domain import get_domain, get_root_domain, get_url_variants
import httpx
import asyncio
from bs4 import BeautifulSoup
from asgiref.sync import async_to_sync
import logging
from playwright.async_api import async_playwright, Browser
from config.settings import FIREFOX_EXECUTABLE_PATH, WEBKIT_EXECUTABLE_PATH
from asgiref.sync import sync_to_async


logger = logging.getLogger(__name__)


def create_search_result_csv(ai_search: AISearch):
    search_results =  SearchResult.objects.filter(ai_search=ai_search)
    headings = ["Backlink On", "Your Link", "Preview", "AI Score", "Price", "Anchor Text", "Directions", "industry"]
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(headings)
    for result in search_results:
        sentences = ResultSentence.objects.filter(search_result=result)
        sentence_texts = "...".join([i.complete_sentence for i in sentences])
        cost = result.site.cost if result.site else ""
        row = [result.url, result.your_link ,sentence_texts, "N/A", cost, result.anchor_text, result.directions, "N/A"]
        writer.writerow(row)
    file.seek(0)
    return file

def create_search_result_csv_response(ai_search: AISearch):
    response = HttpResponse(
            content_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{ai_search.primary_keyword}.csv"'},
    )
    search_results =  SearchResult.objects.filter(ai_search=ai_search)
    writer = csv.writer(response)
    headings = ["Backlink On", "Your Link", "Preview", "AI Score", "Price", "Anchor Text", "Directions", "industry", "type"]
    writer.writerow(headings)
    for result in search_results:
        sentences = ResultSentence.objects.filter(search_result=result)
        sentence_texts = "...".join([i.complete_sentence for i in sentences])
        cost = result.site.cost if result.site else ""
        row = [
            result.url, result.your_link ,sentence_texts, "N/A", cost, result.anchor_text, 
            result.directions, "N/A", result.type
        ]
        writer.writerow(row)
    return response


def update_site_statuses(user: User):
    plan: Subscription = user.plan
    deactivate_count = 0
    activate_count = 0
    if plan:
        allowed_sites = plan.sites_on_linked_list
        user_sites = Site.objects.filter(link_list__user=user).order_by("-pk")
        active_site_count = user_sites.filter(is_active=True).count()
        if allowed_sites:
            if active_site_count > allowed_sites:
                deactivate_count = active_site_count - allowed_sites
                sites = user_sites.filter(is_active=True)[:deactivate_count]
                for site in sites:
                    site.is_active = False
                    site.save()

            if allowed_sites > active_site_count:
                activate_count = allowed_sites - active_site_count
                sites = user_sites.filter(is_active=False)[:activate_count]
                for site in sites:
                    site.is_active = True
                    site.save()
    return activate_count, deactivate_count
                

def update_website_statuses(user: User):
    plan: Subscription = user.plan
    if plan:
        allowed_websites = plan.websites_per_month
        user_websites = Website.objects.filter(user=user).order_by("created_at")
        active_website_count = user_websites.filter(is_removed=False).count()
        if allowed_websites:
            if active_website_count > allowed_websites:
                deactivate_count = active_website_count - allowed_websites
                websites = user_websites.filter(is_removed=True)[:deactivate_count]
                for website in websites:
                    website.is_removed = True
                    website.save()

            if allowed_websites > active_website_count:
                activate_count = allowed_websites - active_website_count
                websites = user_websites.filter(is_removed=False)[:activate_count]
                for website in websites:
                    website.is_removed = False
                    website.save()


def create_domain_and_root(url: str) -> tuple[RootDomain, Domain]:
    """
    Given a URL, extract the domain and root domain, ensure both exist in the database,
    and return them.

    If the domain does not exist, it is created along with the associated root domain 
    (if necessary).

    Args:
        url (str): The full URL from which to extract domain and root domain.

    Returns:
        Tuple[RootDomain, Domain]: A tuple containing the root domain and domain objects.
    """
    domain_url = get_domain(url)
    root_domain_url = get_root_domain(url)

    domain = Domain.objects.filter(address=domain_url).first()

    if not domain:
        root_domain, _ = RootDomain.objects.get_or_create(
            address=root_domain_url
        )
        domain = Domain.objects.create(
            address=domain_url,
            root=root_domain
        )
    else:
        root_domain = domain.root

    return root_domain, domain


def find_link(html_str: str, target_link):
    variants = get_url_variants(target_link)
    soup = BeautifulSoup(html_str, "html.parser")
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if href in variants:
            return True

async def run_headless_check(browser: Browser, backlink: Backlink, max_retries: int = 2):
    logger.debug(f"TRYING HEADLESS {backlink.backlink_on}")

    async def _check():
        def handle_crash():
            logger.debug("Page crashed - handling...")
            # No return value needed here as this is just a handler

        context = await browser.new_context(java_script_enabled=True)
        try:
            # Block heavy assets (images, fonts, media)
            await context.route("**/*", lambda route: asyncio.create_task(
                route.abort()) if route.request.resource_type in ["image", "media", "font"]
                else asyncio.create_task(route.continue_())
            )

            page = await context.new_page()
            page.on("crash", handle_crash)

            # Attempt navigation
            logger.debug(f"GOTO {backlink.backlink_on}")
            try:
                await page.goto(backlink.backlink_on, timeout=15000, wait_until="domcontentloaded")
            except Exception as e:
                logger.debug(f"Navigation failed: {str(e)}")
                return None

            for variant in get_url_variants(backlink.linking_to):
                try:
                    link = await page.query_selector(f'a[href="{variant}"]')
                    if link:
                        logger.debug(f"Found backlink variant: {variant}")
                        return link
                except Exception as e:
                    logger.debug(f"Error checking variant {variant}: {str(e)}")
                    continue
            
            return None

        finally:
            await context.close()

    for attempt in range(max_retries + 1):
        try:
            result = await _check()
            if result is not None:
                return result
        except Exception as e:
            logger.debug(f"Attempt {attempt + 1} failed: {str(e)}")
            if attempt == max_retries:
                logger.debug("Max retries reached")
                return None
            await asyncio.sleep(1)  # Add delay between retries
    
    return None
        

def update_headless_check(link, backlink:Backlink):
    if link:
        logger.debug(f"{backlink.backlink_on} link found in HEADLESS mode")
        backlink.status = BacklinkStatus.LIVE.value
    else:
        logger.debug(f"{backlink.backlink_on} link not found in HEADLESS mode")
        backlink.status = BacklinkStatus.LINK_NOT_FOUND.value

async def run_check(backlink: Backlink, browser: Browser) -> bool:
    logger.debug("checking")
    semaphore = asyncio.Semaphore(20)
    async with semaphore:
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    backlink.backlink_on,
                    timeout=httpx.Timeout(
                        connect=10.0, 
                        read=10.0,
                        write=10.0,
                        pool=10.0,
                    )
                )
                if response.status_code == 200:
                    logger.debug(f"{backlink.backlink_on} 200 page loaded")
                    if backlink.linking_to:
                        found = find_link(response.content, backlink.linking_to)
                        if not found:
                            logger.debug(f"{backlink.backlink_on} link not found")
                            link = await run_headless_check(browser, backlink)
                            update_headless_check(link, backlink)
                        else:
                            logger.debug(f"{backlink.backlink_on} link found")
                            backlink.status = BacklinkStatus.LIVE.value
                    else:
                        logger.debug(f"{backlink.backlink_on} no linking to")
                        backlink.status = BacklinkStatus.LINK_NOT_FOUND.value                    
                else:
                    logger.debug(f"{backlink.backlink_on} error fetching page")
                    link = await run_headless_check(browser, backlink)
                    update_headless_check(link, backlink)

            except Exception as e:
                logger.debug(f"{e=} {backlink.backlink_on=}")
                backlink.status = BacklinkStatus.LINK_NOT_FOUND.value
                backlink.check_count = F("check_count") + 1
            
            except httpx.ReadTimeout:
                logger.debug(f"{backlink.backlink_on} read timeout, trying headless")
                #link = run_headless_check(browser, backlink)
                #update_headless_check(link, backlink)

            try:
                await backlink.arefresh_from_db(fields=["pk"])
                await backlink.asave()
            except Exception as e:
                logger.debug(f"{backlink.backlink_on} error saving/refreshing {e}")
                pass


@sync_to_async
def get_last_plan(user):
    return UserPlan.objects.filter(user=user).order_by("-created_at").first()


@sync_to_async
def get_backlinks(user, available_checks):
    return list(
        Backlink.objects.filter(user=user)
        .exclude(status=BacklinkStatus.LIVE.value)
        .select_related("user")
        .order_by("check_count", "created_at", "user", "accepted_by")[:available_checks]
    )


async def start_async(backlinks):
    async with async_playwright() as playwright:
        if FIREFOX_EXECUTABLE_PATH:
            browser = await playwright.firefox.launch(executable_path=FIREFOX_EXECUTABLE_PATH, args=["--disable-update"])
        else:
            browser = await playwright.firefox.launch()
            
        tasks = [run_check(backlink, browser) for backlink in backlinks]
        await asyncio.gather(*tasks)
        await browser.close()


def check_user_backlinks(user: User, backlinks: list[Backlink] = []):
    available_checks = user.available_backlink_checks
    if available_checks <= 0:
        return

    async def orchestrate():
        last_plan = await get_last_plan(user)
        if not last_plan:
            return
        if not backlinks:
            backlinks_data = await get_backlinks(user, available_checks)
        else:
            backlinks_data = backlinks[:available_checks]
        await start_async(backlinks_data)

    # Run async orchestration depending on the loop state
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        asyncio.create_task(orchestrate())
    else:
        asyncio.run(orchestrate())