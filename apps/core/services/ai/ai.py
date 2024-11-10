from .requester import CrawlClient, ResultClient


crawl_client = CrawlClient()
results_client = ResultClient()


class AICRAWLER():
    def crawl_sites(urls: list):
        data = {"url": urls}
        endpoint = "scrape"
        return crawl_client.post(endpoint, data=data)

class AIResultsFetcher():
    def get_results():
        pass