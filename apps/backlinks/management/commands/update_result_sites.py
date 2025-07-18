from django.core.management.base import BaseCommand
from accounts.models import User
from backlinks.service import update_site_statuses
from backlinks.models import Site, SearchResult, Domain, RootDomain
from core.utils.domain import get_domain, get_root_domain
from collections import defaultdict


class Command(BaseCommand):
    help = 'update site states'

    def add_arguments(self, parser):
        pass

    def handle(self, *args, **options):
        add_site_to_results()
        self.stdout.write(self.style.SUCCESS('✅ Done!'))


def add_site_to_results():
    domain_cache = {}
    root_domain_cache = {}

    updated_results = []

    queryset = SearchResult.objects.filter(
        site__isnull=True,
        ai_search__isnull=False
    ).select_related("ai_search").iterator(chunk_size=100)

    for r in queryset:
        domain_url = get_domain(r.url)
        root_domain_url = get_root_domain(r.url)

        # Find site
        site = Site.objects.filter(
            link_list=r.ai_search.source,
            domain__root__address=root_domain_url
        ).first()
        r.site = site

        # Handle domain and root domain
        if domain_url in domain_cache:
            domain = domain_cache[domain_url]
        else:
            domain = Domain.objects.filter(address=domain_url).select_related("root").first()

            if domain:
                root_domain_cache[root_domain_url] = domain.root
            else:
                if root_domain_url in root_domain_cache:
                    root_domain = root_domain_cache[root_domain_url]
                else:
                    root_domain, _ = RootDomain.objects.get_or_create(address=root_domain_url)
                    root_domain_cache[root_domain_url] = root_domain

                domain = Domain.objects.create(address=domain_url, root=root_domain)

            domain_cache[domain_url] = domain

        r.domain = domain
        updated_results.append(r)

        # Optional: flush to DB in chunks if extremely large
        if len(updated_results) >= 500:
            SearchResult.objects.bulk_update(updated_results, fields=["domain", "site"])
            updated_results = []

    # Final flush
    if updated_results:
        SearchResult.objects.bulk_update(updated_results, fields=["domain", "site"])
