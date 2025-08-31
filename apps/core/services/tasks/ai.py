from core.services.ai.ai import AICRAWLER, AIResultsFetcher
from backlinks.models import AISearch, Site, SearchResult, LinkList, Domain, ResultSentence, UserSearch, RootDomain
from backlinks.enums import SearchStatus, LinkFinderStatus
from django.db import transaction
from core.utils.domain import get_domain
from requests.exceptions import JSONDecodeError, ConnectTimeout
from authors.models import LinkICanBuild


ai_crawler = AICRAWLER
ai_results_fetcher = AIResultsFetcher



def scrape_urls(link_list_uid=None, urls:list[str]=[]):
    link_list = LinkList.objects.filter(uid=link_list_uid).first()
    domains = []
    if link_list:
        sites = Site.objects.filter(link_list=link_list)
        domains = [site.domain.address for site in sites]

    domains = domains + urls
    r = ai_crawler.crawl_sites(domains)
    if r.status_code == 200:
        json = r.json()
        if json.get("message") == "All domains were successfully scraped." or json.get("message") == 'All requested domains have been previously scraped.':
            for site in sites:
                if site.domain:
                    site.domain.status = Domain.StatusEnum.READY.value
                    site.domain.forwarded_for_scraping = True
                    site.domain.is_scraped = True
                    site.domain.save()
                    site.status = Site.StatusEnum.READY.value
                    site.domain.root.scrape_status = RootDomain.ScrapeStatus.COMPLETED.value
                    site.domain.root.save()
                    site.save()
        if json.get("message") == "All requested domains were inaccessible and could not be scraped.":
            for site in sites:
                if site.domain:
                    site.domain.status = Domain.StatusEnum.FAILED.value
                    site.domain.is_scraped = False
                    site.domain.save()
                    site.status = Site.StatusEnum.READY.value
                    site.domain.root.scrape_status = RootDomain.ScrapeStatus.FAILED.value
                    site.domain.root.save()
                    site.save()
        for address in json.get("domains_already_scraped", []):
            domain_instance = Domain.objects.filter(address=address).first()
            if domain_instance:
                domain_instance.forwarded_for_scraping = True
                domain_instance.is_scraped = True
                domain_instance.status = Site.StatusEnum.READY.value
                domain_instance.save()
        for address in json.get("domains_scraped", []):
            domain_instance = Domain.objects.filter(address=address).first()
            if domain_instance:
                domain_instance.forwarded_for_scraping = True
                domain_instance.status = Site.StatusEnum.READY.value
                domain_instance.is_scraped = True
                site.domain.root.scrape_status = RootDomain.ScrapeStatus.COMPLETED.value
                site.domain.root.save()
                domain_instance.save()
        for address in json.get("domains_not_accessed", []):
            domain_instance = Domain.objects.filter(address=address).first()
            if domain_instance:
                domain_instance.is_scraped = False
                domain_instance.status = Site.StatusEnum.FAILED.value
                domain_instance.scrape_status = RootDomain.ScrapeStatus.FAILED.value
                domain_instance.root.save()
                domain_instance.save()
    else:
        link_list.status = LinkFinderStatus.FAILED.value
    return r.text


def fetch_search_results(search_uid, *, is_rerun=False, user_search:UserSearch=None):
    print("1")
    ai_search = AISearch.objects.filter(uid=search_uid).first()
    if ai_search:
        print("2")
        landing_page = ai_search.website.url
        topics = ai_search.generated_phrases + [ai_search.primary_keyword]
        sites = Site.objects.filter(link_list=ai_search.source, is_active=True)
        print(sites)
        search_result = SearchResult.objects.filter(ai_search=ai_search)
        if is_rerun and search_result.exists():
            last_search = UserSearch.objects.filter(ai_search=ai_search).order_by("-created_at")[1]
            last_search_timestamp = last_search.created_at
            sites = sites.filter(created_at__gte=last_search_timestamp)
        urls = ",".join([site.url for site in sites])
        if not ai_search.source:
            sites = LinkICanBuild.objects.all().select_related("domain", "domain__root")
            urls = ",".join([site.domain.root.address for site in sites])
        if not urls:
            print("3")
            return
        try:
            print("4")
            r = ai_results_fetcher.request_results(landing_page, topics, urls, str(ai_search.uid))
            print(r.status_code)
            print("5")
            if r.status_code != 200:
                ai_search.status = SearchStatus.FAILED.value
                ai_search.state = SearchStatus.FAILED.value
                ai_search.save()
                user_search.is_used = False
                user_search.save()
            try: 
                return r.json()
            except JSONDecodeError:
                return r.text
        except ConnectTimeout:
            user_search.is_used = False
            user_search.save()
            ai_search.status = SearchStatus.FAILED.value
            ai_search.state = SearchStatus.FAILED.value
            ai_search.save()
            return "timed out"
        except Exception as e:
            print(e)
            user_search.is_used = False
            user_search.save()
            ai_search.status = SearchStatus.FAILED.value
            ai_search.state = SearchStatus.FAILED.value
            ai_search.save()
    return r.text