from core.services.ai.ai import AICRAWLER, AIResultsFetcher
from backlinks.models import AISearch, Site, Result


ai_crawler = AICRAWLER
ai_results_fetcher = AIResultsFetcher

def send_ai_search(search_uid):
    search = AISearch.objects.filter(uid=search_uid).first()
    sites = Site.objects.filter(link_list=search.source)
    urls = [i.url for i in sites]
    existing_results = Result.objects.filter(url__in=urls)
    existing_result_urls = [i.url for i in existing_results]
    final_urls = [url for url in  urls if url not in existing_results]
    r = ai_crawler.crawl_sites(final_urls)
    if r.status_code == 200:
        result = r.json()
        if result["domains_scraped"]:
            pass
        if result["domains_not_accessed"]:
            pass