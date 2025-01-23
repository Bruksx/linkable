from .requester import CrawlClient, ResultClient


crawl_client = CrawlClient()
results_client = ResultClient()


class AICRAWLER():
    def crawl_sites(urls: list):
        url_string = ",".join(urls)
        data = {"url": url_string}
        endpoint = "scrape"
        print(data)
        return crawl_client.post(endpoint, data=data)

class AIResultsFetcher():
    def get_results(landing_page, topic, domain_list_input):
        endpoint = "search_results"
        data = {
            "landing_page": landing_page,
            "topic": topic,
            "domain_list_input": domain_list_input,
        }
        return results_client.post(endpoint, data=data)