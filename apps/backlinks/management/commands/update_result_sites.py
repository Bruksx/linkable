from django.core.management.base import BaseCommand
from accounts.models import User
from backlinks.service import update_site_statuses
from backlinks.models import Site, SearchResult, Domain, RootDomain
from core.utils.domain import get_domain, get_root_domain

class Command(BaseCommand):
    help = 'update site states'

    def add_arguments(self, parser):
        pass

    def handle(self, *args, **options):
        add_site_to_results()
        self.stdout.write(self.style.SUCCESS('✅ Done!'))



def add_site_to_results():
    results = SearchResult.objects.filter(
        site__isnull=True, 
        ai_search__isnull=False
        ).select_related(
            "ai_search", 
            "site",
            "domain",
        )

    for r in results:

        domain_url = get_domain(r.url)
        root_domain_url = get_root_domain(r.url)

        site = Site.objects.filter(link_list=r.ai_search.source, domain__root__address=root_domain_url).first()
        r.site = site

        domain = Domain.objects.filter(address=domain_url).first()

        if not domain:
            root_domain, _ = RootDomain.objects.get_or_create(
                address=root_domain_url
            )
            domain = Domain.objects.create(
                address=domain_url,
                root=root_domain
            )
        else:
            root_domain = domain.root
        r.domain = domain
    SearchResult.objects.bulk_update(results, fields=["domain", "site"])