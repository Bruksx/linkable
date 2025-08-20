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
import logging
from playwright.async_api import async_playwright, Browser
from playwright.sync_api import sync_playwright, Browser as SyncBrowser
from config.settings import FIREFOX_EXECUTABLE_PATH, WEBKIT_EXECUTABLE_PATH, CHROME_EXECUTABLE_PATH
from asgiref.sync import sync_to_async
from django_q.tasks import async_task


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
        context = await browser.new_context(java_script_enabled=True)
        try:
            # Block heavy assets (images, fonts, media)
            await context.route("**/*", lambda route: asyncio.create_task(
                route.abort()) if route.request.resource_type in ["image", "media", "font"]
                else asyncio.create_task(route.continue_())
            )

            page = await context.new_page()

            # Attempt navigation
            logger.debug(f"GOTO {backlink.backlink_on}")
            await page.goto(backlink.backlink_on, timeout=10000, wait_until="domcontentloaded")
            for variant in get_url_variants(backlink.linking_to):
                link = await page.query_selector(f'a[href="{variant}"]')
                if link:
                    logger.debug(f"Found backlink variant: {variant}")
                    return link
            return None

        finally:
            await context.close()

    for attempt in range(1, max_retries + 1):
        try:
            result = await _check()
            if result:
                return result
            break  # No link found, no need to retry
        except Exception as e:
            if "Page crashed" in str(e):
                logger.warning(f"Page crashed on attempt {attempt}/{max_retries}, retrying...")
                await asyncio.sleep(1)
                continue
            logger.error(f"Error in headless check: {e}")
            break

    logger.debug("No backlink found or page kept crashing.")
    return None


def independent_headless_task(backlink: Backlink):
    found = None
    with sync_playwright() as p:
        if FIREFOX_EXECUTABLE_PATH:
            browser = p.firefox.launch(executable_path=FIREFOX_EXECUTABLE_PATH)
        else:
            browser = p.firefox.launch()
        page = browser.new_page()
        try:
            page.goto(backlink.backlink_on, timeout=10000, wait_until="domcontentloaded")
            for variant in get_url_variants(backlink.linking_to):
                link = page.query_selector(f'a[href="{variant}"]')
                if link:
                    logger.debug(f"Found backlink variant: {variant}")
                    found = "Found backlink variant: {variant}"
                    backlink.status = BacklinkStatus.LIVE.value
                    backlink.save()
                    browser.close()
                    return found
        except:
            backlink.status = BacklinkStatus.LINK_NOT_FOUND.value
            browser.close()
            return found


        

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
                            backlink.status = BacklinkStatus.LINK_NOT_FOUND.value 
                            #link = await run_headless_check(browser, backlink)
                            #update_headless_check(link, backlink)
                        else:
                            logger.debug(f"{backlink.backlink_on} link found")
                            backlink.status = BacklinkStatus.LIVE.value
                    else:
                        logger.debug(f"{backlink.backlink_on} no linking to")
                        backlink.status = BacklinkStatus.LINK_NOT_FOUND.value                    
                else:
                    logger.debug(f"{backlink.backlink_on} error fetching page")
                    backlink.status = BacklinkStatus.LINK_NOT_FOUND.value 
                    #link = await run_headless_check(browser, backlink)
                    #update_headless_check(link, backlink)
            
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                logger.debug(f"{backlink.backlink_on} {e}, trying headless")
                backlink.status = BacklinkStatus.LINK_NOT_FOUND.value 
                #link = await run_headless_check(browser, backlink)
                #update_headless_check(link, backlink)
            
            except Exception as e:
                logger.debug(f"{e=} {backlink.backlink_on=}")
                backlink.status = BacklinkStatus.LINK_NOT_FOUND.value

            try:
                backlink.check_count += 1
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
            browser = await playwright.firefox.launch(executable_path=FIREFOX_EXECUTABLE_PATH, slow_mo= 20 * 1000)
        else:
            browser = await playwright.firefox.launch(slow_mo= 20 * 1000)
            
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


def check_non_live_backlinks():
    backlinks = Backlink.objects.filter(status=BacklinkStatus.LINK_NOT_FOUND.value).order_by("check_count")[:100]
    for backlink in backlinks:
        async_task(
            independent_headless_task(backlink),
            q_options={
                "timeout": 60 * 2,
            }
        )