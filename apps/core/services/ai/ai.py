from .requester import CrawlClient, ResultClient


crawl_client = CrawlClient()
results_client = ResultClient()


class AICRAWLER():

    @classmethod
    def crawl_sites(cls, urls: list):
        url_string = ",".join(urls)
        data = {"url": url_string}
        endpoint = "scrape"
        return crawl_client.post(endpoint, data=data)
    
    @classmethod
    def recrawl_domain(cls, domains: list[str]):
        endpoint = f"domain/recrawl"
        data = {
            "urls": domains
        }
        return crawl_client.post(endpoint, data=data)
    
    @classmethod
    def stop_crawl(cls, domains: list[str]):
        data = {
            "urls": domains
        }
        endpoint = f"domain/stop"
        return crawl_client.post(endpoint, data=data)


class AIResultsFetcher():
    @classmethod
    def request_results(cls, landing_page, topic: list, domain_list_input, search_result_uid):
        endpoint = "search"
        data = {
            "search_result_uid": search_result_uid,
            "landing_page": landing_page,
            "seedkeys": ",".join(topic),
            "domain_list_input": domain_list_input,
        }
        return results_client.post(endpoint, data=data)
    
    @classmethod
    def generate_seed_keys(cls, topics, user_uid, landing_page):
        endpoint = "generate_seedkeys"
        data = {
            "topic": topics, 
            "landing_page": landing_page, 
            "search_result_uid": user_uid
        }
        return results_client.post(endpoint, data=data)