from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from backlinks.models import RootDomain 


class Command(BaseCommand):
    help = "Remove duplicate Rootdomain entries based on the 'address' field, keeping the first one."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Checking duplicates in Rootdomain.address...")

        duplicates = (
            RootDomain.objects.values("address")
            .annotate(count=Count("id"))
            .filter(count__gt=1)
        )

        total_deleted = 0

        for dup in duplicates:
            address = dup["address"]
            qs = RootDomain.objects.filter(address=address).order_by("id")
            to_delete = qs[1:]  # keep the first, delete the rest
            count = to_delete.count()
            if count > 0:
                to_delete.delete()
                total_deleted += count
                self.stdout.write(f"Deleted {count} duplicates for address='{address}'")
        if total_deleted == 0:
            self.stdout.write(self.style.SUCCESS("No duplicates found."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Deleted {total_deleted} duplicate records."))