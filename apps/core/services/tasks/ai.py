from core.services.ai.ai import AICRAWLER, AIResultsFetcher
from backlinks.models import AISearch, Site, Result, LinkList, Domain
from backlinks.enums import SearchStatus


ai_crawler = AICRAWLER
ai_results_fetcher = AIResultsFetcher



def scrape_urls(link_list_uid):
    link_list = LinkList.objects.filter(uid=link_list_uid).first()
    if link_list:
        sites = Site.objects.filter(link_list=link_list, domain__is_scraped=False)
        domains = [site.domain.address for site in sites]
        r = ai_crawler.crawl_sites(domains)
        if r.status_code == 200:
            json = r.json()
            for address in json.get("domains_already_scraped"):
                domain_instance = Domain.objects.filter(address=address).first()
                domain_instance.is_scraped = True
                domain_instance.save()
            for address in json.get("domains_scraped"):
                domain_instance = Domain.objects.filter(address=address).first()
                domain_instance.is_scraped = True
                domain_instance.save()
        return r.json()
    return True


def fetch_search_results(search_uid):
    ai_search = AISearch.objects.filter(uid=search_uid).first()
    if ai_search:
        landing_page = ai_search.website.url
        topic = ai_search.primary_keyword
        sites = Site.objects.filter(link_list=ai_search.source)
        urls = [site.url for site in sites]
        r = ai_results_fetcher.get_results(landing_page, topic, urls)
        print(r.json())