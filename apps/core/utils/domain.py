from urllib.parse import urlparse
import tldextract

def get_domain(url):
    parsed_url = urlparse(url)
    return parsed_url.netloc

def is_root_domain(url):
    extracted = tldextract.extract(url)
    return extracted.subdomain == ""


def get_root_domain(url):
    root = tldextract.extract(url)
    return root.registered_domain
