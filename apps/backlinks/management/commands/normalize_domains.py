from django.core.management.base import BaseCommand
from django.db import transaction
from authors.models import LinkICanBuild
from backlinks.models import Site, SearchResult, Backlink, Domain
from backlinks.service import create_domain_and_root


class Command(BaseCommand):
    help = "Normalize domains across Site, LinkICanBuild, SearchResult, and Backlink models."

    @transaction.atomic
    def handle(self, *args, **options):
        # Process Sites
        sites = Site.objects.exclude(url=None)
        self.stdout.write(f"Processing {sites.count()} Site records...")
        updated_sites = 0
        for s in sites:
            _, domain = create_domain_and_root(s.url)
            if s.domain != domain:
                s.domain = domain
                s.save(update_fields=["domain"])
                updated_sites += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated_sites} Site records."))

        # Process LinkICanBuild
        links = LinkICanBuild.objects.exclude(site=None)
        self.stdout.write(f"Processing {links.count()} LinkICanBuild records...")
        updated_links = 0
        for l in links:
            _, domain = create_domain_and_root(l.site)
            if l.domain != domain:
                l.domain = domain
                l.save(update_fields=["domain"])
                updated_links += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated_links} LinkICanBuild records."))

        # Process SearchResults
        search_results = SearchResult.objects.exclude(url=None)
        self.stdout.write(f"Processing {search_results.count()} SearchResult records...")
        updated_results = 0
        for sr in search_results:
            _, domain = create_domain_and_root(sr.url)
            if sr.domain != domain:
                sr.domain = domain
                sr.save(update_fields=["domain"])
                updated_results += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated_results} SearchResult records."))

        # Process Backlinks
        backlinks = Backlink.objects.exclude(backlink_on=None)
        self.stdout.write(f"Processing {backlinks.count()} Backlink records...")
        updated_backlinks = 0
        for b in backlinks:
            _, domain = create_domain_and_root(b.backlink_on)
            if b.backlink_on_domain != domain:
                b.backlink_on_domain = domain
                b.save(update_fields=["backlink_on_domain"])
                updated_backlinks += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated_backlinks} Backlink records."))

        domains = Domain.objects.filter(root=None)
        updated_domains = 0
        self.stdout.write(f"Processing {domains.count()} domain records...")
        for d in domains:
            self.stdout.write(self.style.SUCCESS(f"Updating {d.address}"))
            create_domain_and_root(d.address)
            updated_domains += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated_domains} domain records."))

        self.stdout.write(self.style.SUCCESS("Domain normalization completed successfully."))