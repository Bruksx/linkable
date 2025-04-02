from urllib.parse import urlparse
import tldextract

def get_domain(url):
    result = tldextract.extract(url)
    dot = "." if result.subdomain else ""
    return f"{result.subdomain}{dot}{result.registered_domain}"

def is_root_domain(url):
    extracted = tldextract.extract(url)
    return extracted.subdomain == ""


def get_root_domain(url):
    root = tldextract.extract(url)
    return root.registered_domain
