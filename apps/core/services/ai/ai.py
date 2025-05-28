from .requester import CrawlClient, ResultClient


crawl_client = CrawlClient()
results_client = ResultClient()


class AICRAWLER():
    def crawl_sites(urls: list):
        url_string = ",".join(urls)
        data = {"url": url_string}
        endpoint = "scrape"
        return crawl_client.post(endpoint, data=data)

class AIResultsFetcher():
    def request_results(landing_page, topic: list, domain_list_input, search_result_uid):
        endpoint = "search_results"
        data = {
            "search_result_uid": search_result_uid,
            "landing_page": landing_page,
            "topic": ",".join(topic),
            "domain_list_input": domain_list_input,
        }
        return results_client.post(endpoint, data=data)
    
    def generate_seed_keys(topics, user_uid, landing_page):
        endpoint = "generate_seedkeys"
        data = {
            "topic": topics, 
            "landing_page": landing_page, 
            "search_result_uid": user_uid
        }
        return results_client.post(endpoint, data=data)