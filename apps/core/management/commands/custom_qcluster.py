# core/management/commands/smart_qcluster.py
"""
Starts Django‑Q2’s worker cluster *after* making sure a set of
scheduled jobs exist.  Think of it as ``python manage.py qcluster``
with a safety net for your recurring tasks.

Usage
-----
$ python manage.py qcluster        # normal
$ python manage.py smart_qcluster --workers 4 # any qcluster flag
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandParser, CommandError
from django.core.management import call_command
from django.utils import timezone
from django_q.models import Schedule


REQUIRED_SCHEDULES = [
    {
        "func": "backlinks.schedules.update_long_pending_searches",
        "name": "Update long pending tasks",
        "schedule_type": Schedule.CRON,
        "cron": "0 */6 * * *",
    },
    {
        "func": "backlinks.schedules.forward_domains_for_scraping",
        "name": "Forward Domains For Scraping",
        "schedule_type": Schedule.CRON,
        "cron": "0 * * * *", #every hour
    },
    {
        "func": "backlinks.schedules.update_backlink_states",
        "name": "Update all users backlink states",
        "schedule_type": Schedule.CRON,
        "cron": "0 5 * * *",
    },
    {
        "func": "backlinks.schedules.check_non_live_backlinks",
        "name": "Update None Live backlink states",
        "schedule_type": Schedule.CRON,
        "cron": "0 7 * * *",
    },
    {
        "func": "webhooks.schedules.clear_webhook_requests",
        "name": "Clear Webhooks Table",
        "schedule_type": Schedule.CRON,
        "cron": "0 0 28-31 * *",
    },
]


class Command(BaseCommand):
    help = "Ensure critical scheduled tasks exist, then delegate to `qcluster`."

    def add_arguments(self, parser: CommandParser):
        parser.add_argument(
            "--noop",
            action="store_true",
            help="Show what would be created but do not touch the DB.",
        )
        # absorb every other flag without validating—forward to qcluster
        parser.add_argument("qcluster_args", nargs="*", help="Arguments for qcluster")

    # ------------------------------------------------------------------
    # create missing schedules
    # ------------------------------------------------------------------
    def _ensure_schedules(self, noop=False):
        created = []
        deleted = []

        for spec in REQUIRED_SCHEDULES:
            schedule = Schedule.objects.filter(name=spec["name"]).first()
            if schedule:
                for key in spec:
                    if hasattr(schedule, key):
                        setattr(schedule, key, spec[key])
                schedule.save()
            if noop and not schedule:
                self.stdout.write(
                    self.style.WARNING(f"[NOOP] would create schedule: {spec['name']}")
                )
            if not noop and not schedule:
                Schedule.objects.create(**spec)
                created.append(spec["name"])

        schedule_names = [i["name"] for i in REQUIRED_SCHEDULES]
        removed_schedules = Schedule.objects.exclude(name__in=schedule_names)
        for i in removed_schedules:
            if noop:
                self.stdout.write(
                    self.style.WARNING(f"[NOOP] would delete schedule: {i.name}")
                )
            if not noop:
                i.delete()
                deleted.append(i.name)
        return created, deleted

    # ------------------------------------------------------------------
    # main entry
    # ------------------------------------------------------------------
    def handle(self, *args, **options):
        noop = options.pop("noop", False)
        qcluster_args = options.pop("qcluster_args", [])

        self.stdout.write("⇢ Checking for required schedules …")
        new_jobs, deleted_jobs = self._ensure_schedules(noop=noop)
        if new_jobs and not noop:
            self.stdout.write(
                self.style.SUCCESS(f"✓ Created {len(new_jobs)} new schedules: {', '.join(new_jobs)}")
            )
        if deleted_jobs and not noop:
            self.stdout.write(
                self.style.NOTICE(f"✓ Deleted {len(deleted_jobs)} deleted schedules: {', '.join(deleted_jobs)}")
            )
        elif not new_jobs:
            self.stdout.write(self.style.SUCCESS("✓ All schedules already present."))

        if noop:
            self.stdout.write(self.style.WARNING("NOOP mode – not starting qcluster."))
            return

        self.stdout.write("⇢ Starting Django‑Q cluster …\n")
        try:
            # Hand off to the real qcluster command with whatever flags were supplied.
            call_command("qcluster", *qcluster_args)
        except CommandError as e:
            raise CommandError(f"Failed to start qcluster: {e}")
