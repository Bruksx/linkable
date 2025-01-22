from core.services.ai.ai import AICRAWLER, AIResultsFetcher
from backlinks.models import AISearch, Site, SearchResult, LinkList, Domain, ResultSentence
from backlinks.enums import SearchStatus, LinkFinderStatus
from django.db import transaction
from core.utils.domain import get_domain


ai_crawler = AICRAWLER
ai_results_fetcher = AIResultsFetcher



def scrape_urls(link_list_uid):
    link_list = LinkList.objects.filter(uid=link_list_uid).first()
    if link_list:
        sites = Site.objects.filter(link_list=link_list)
        domains = [site.domain.address for site in sites]
        r = ai_crawler.crawl_sites(domains)
        print(r.json())
        if r.status_code == 200:
            json = r.json()
            if json.get("message") == "All domains were successfully scraped." or json.get("message") == 'All requested domains have been previously scraped.","domains_scraped':
                for site in sites:
                    site.domain.status = Domain.StatusEnum.READY.value
                    site.domain.is_scraped = True
                    site.domain.save()
                    site.status = Site.StatusEnum.READY.value
                    site.save()
            if json.get("message") == "All requested domains were inaccessible and could not be scraped.":
                for site in sites:
                    site.domain.status = Domain.StatusEnum.FAILED.value
                    site.domain.is_scraped = False
                    site.domain.save()
                    site.status = Site.StatusEnum.READY.value
                    site.save()
            for address in json.get("domains_already_scraped", []):
                domain_instance = Domain.objects.filter(address=address).first()
                domain_instance.is_scraped = True
                domain_instance.status = Site.StatusEnum.READY.value
                domain_instance.save()
            for address in json.get("domains_scraped", []):
                domain_instance = Domain.objects.filter(address=address).first()
                domain_instance.status = Site.StatusEnum.READY.value
                domain_instance.is_scraped = True
                domain_instance.save()
            for address in json.get("domains_not_accessed", []):
                domain_instance = Domain.objects.filter(address=address).first()
                domain_instance.is_scraped = False
                domain_instance.status = Site.StatusEnum.FAILED.value
                domain_instance.save()
        else:
            link_list.status = LinkFinderStatus.FAILED.value
        return r.text


def fetch_search_results(search_uid):
    ai_search = AISearch.objects.filter(uid=search_uid).first()
    if ai_search:
        landing_page = ai_search.website.url
        topic = ai_search.primary_keyword
        sites = Site.objects.filter(link_list=ai_search.source)
        urls = ",".join([site.url for site in sites])
        r = ai_results_fetcher.get_results(landing_page, topic, urls)
        print(r.text)
        if r.status_code == 200:
            with transaction.atomic():
                ai_search.results = r.json()
                ai_search.status = SearchStatus.BUILT.value
                ai_search.save()
                for result_dict in r.json()["result"]:
                    result = SearchResult(
                        ai_search= ai_search, 
                        url = result_dict.get("url"),
                        site = Site.objects.filter(link_list__user=ai_search.website.user).first(),
                    )
                    domain_url = get_domain(result.url)
                    domain, _ = Domain.objects.get_or_create(address=domain_url)
                    result.domain = domain
                    result.save()
                    for sentence_dict in result_dict.get("sentences"):
                        sentence = ResultSentence(
                            search_result = result,
                            highlight_link = sentence_dict.get("highlight_link"),
                            complete_sentence = sentence_dict.get("complete_sentence")
                        )
                        sentence.save()
            return r.json()
    return r.text