# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from django.core.management.base import BaseCommand

from task_monitor.cleanup import prune_task_runs


class Command(BaseCommand):
    help = (
        "Delete django-q task runs whose newest task stopped more than TASK_RETENTION_DAYS ago (90 by default), "
        "keeping runs with an unacknowledged failure"
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="delete nothing; report what would be deleted")

    def handle(self, *args, dry_run=False, **options):
        result = prune_task_runs(dry_run=dry_run)
        # the message is "<state>:<reason>"; the reason says it all
        self.stdout.write(result["message"].split(":", 1)[1])
