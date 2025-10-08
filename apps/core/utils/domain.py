from urllib.parse import urlparse
import tldextract
import logging


logger = logging.getLogger(__name__)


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


def get_url_variants(url) -> list[str]:
    parsed = urlparse(url)
    url_without_protocol = parsed.netloc + parsed.path
    variants = [
        url_without_protocol,
        f"https://{url_without_protocol}",
        f"http://{url_without_protocol}",
        f"https://{url_without_protocol}".rstrip("/"),
        f"http://{url_without_protocol}".rstrip("/"),
        f"https://{url_without_protocol}/",
        f"http://{url_without_protocol}/",
    ]
    return variants