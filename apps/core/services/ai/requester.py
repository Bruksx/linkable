import requests
from config.settings import SEARCH_BASE_URL, SEARCH_API_KEY, CRAWLER_BASE_URL, CRAWLER_API_KEY


class BaseClient():
    def __init__(self, base_url, api_key) -> None:
        self.__base_url = base_url
        self.__api_key = api_key
    
    def get(self, endpoint, data) -> requests.models.Response:
        url = self.__base_url + endpoint
        data["apiKey"] = self.__api_key
        return requests.get(url, data=data, timeout=60 * 3)
    
    def post(self, endpoint, data) -> requests.models.Response:
        url = self.__base_url + endpoint
        data["apiKey"] = self.__api_key
        return requests.post(url, json=data, timeout=60 * 3)


class CrawlClient(BaseClient):
    def __init__(self) -> None:
        super().__init__(CRAWLER_BASE_URL, CRAWLER_API_KEY)


class ResultClient(BaseClient):
    def __init__(self) -> None:
        super().__init__(SEARCH_BASE_URL, SEARCH_API_KEY)
    
    def post(self, endpoint, data) -> requests.models.Response:
        url = self.__base_url + endpoint
        data["apiKey"] = self.__api_key
        return requests.post(url, data=data, timeout=60 * 3)