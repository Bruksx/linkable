from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from backlinks.models import RootDomain , Domain


class Command(BaseCommand):
    help = "Remove duplicate RootDomain and Domain entries based on the 'address' field, keeping the first one."

    @transaction.atomic
    def handle(self, *args, **options):
        total_deleted = 0

        # --- Clean RootDomain duplicates ---
        self.stdout.write("Checking duplicates in RootDomain.address...")

        root_duplicates = (
            RootDomain.objects.values("address")
            .annotate(count=Count("id"))
            .filter(count__gt=1)
        )

        for dup in root_duplicates:
            address = dup["address"]
            qs = RootDomain.objects.filter(address=address).order_by("id")
            to_delete = qs[1:]  # keep the first
            count = to_delete.count()
            if count > 0:
                to_delete.delete()
                total_deleted += count
                self.stdout.write(f"Deleted {count} RootDomain duplicates for address='{address}'")

        # --- Clean Domain duplicates ---
        self.stdout.write("Checking duplicates in Domain.address...")

        domain_duplicates = (
            Domain.objects.values("address")
            .annotate(count=Count("id"))
            .filter(count__gt=1)
        )

        for dup in domain_duplicates:
            address = dup["address"]
            qs = Domain.objects.filter(address=address).order_by("id")
            to_delete = qs[1:]  # keep the first
            count = to_delete.count()
            if count > 0:
                to_delete.delete()
                total_deleted += count
                self.stdout.write(f"Deleted {count} Domain duplicates for address='{address}'")

        # --- Final report ---
        if total_deleted == 0:
            self.stdout.write(self.style.SUCCESS("No duplicates found in RootDomain or Domain."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Deleted {total_deleted} duplicate records."))