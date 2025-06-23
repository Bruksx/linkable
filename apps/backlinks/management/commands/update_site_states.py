from django.core.management.base import BaseCommand
from accounts.models import User
from backlinks.service import update_site_statuses

class Command(BaseCommand):
    help = 'update site states'

    def add_arguments(self, parser):
        pass

    def handle(self, *args, **options):
        count = options.get('count')
        self.stdout.write(f"Processing {count or 'all'} items...")
        users = User.objects.exclude(plan=None)
        for user in users:
            a_count, d_count = update_site_statuses(user)
            self.stdout.write(self.style.SUCCESS(f'user: {user.email} activated {a_count}, deactivated {d_count}'))
        self.stdout.write(self.style.SUCCESS('✅ Done!'))
