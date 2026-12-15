# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""
Copy the ignore rules and acknowledgements from Tufts' tufts_local app, which kept them before
task_monitor did. tufts_local's own migration 0003, which drops its tables, depends on this one, so
in a single `migrate` the copy always comes first. On a site that never had tufts_local the tables
aren't there, and this does nothing.

The copies get new primary keys: nothing refers to the old ones.
"""

from django.conf import settings
from django.db import migrations

LEGACY_RULES = "tufts_local_ignoredtask"
LEGACY_ACKNOWLEDGEMENTS = "tufts_local_taskacknowledgement"


def _rows(cursor, table, columns):
    names = ", ".join(columns)
    cursor.execute(f"SELECT {names} FROM {table}")  # noqa: S608 - fixed names, no input
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _restore_timestamp(model, key, field, row):
    """Put a copied row's original time back: auto_now_add stamps the insert's own time, whatever the object held."""
    model.objects.filter(**key).update(**{field: row[field]})


def copy_from_tufts_local(apps, schema_editor):
    """Copy the ignore rules and acknowledgements from tufts_local's tables, if they exist."""
    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    IgnoredTask = apps.get_model("task_monitor", "IgnoredTask")
    TaskAcknowledgement = apps.get_model("task_monitor", "TaskAcknowledgement")
    Task = apps.get_model("django_q", "Task")
    User = apps.get_model(settings.AUTH_USER_MODEL)

    with connection.cursor() as cursor:
        if LEGACY_RULES in tables:
            rules = _rows(cursor, LEGACY_RULES, ["field", "pattern", "reason", "created"])
            IgnoredTask.objects.bulk_create([IgnoredTask(**row) for row in rules], ignore_conflicts=True)
            for row in rules:
                _restore_timestamp(IgnoredTask, {"field": row["field"], "pattern": row["pattern"]}, "created", row)

        if LEGACY_ACKNOWLEDGEMENTS in tables:
            rows = _rows(
                cursor, LEGACY_ACKNOWLEDGEMENTS, ["task_id", "acknowledged_by_id", "acknowledged_at", "reason"]
            )
            # tufts_local's acknowledgements cascade with their tasks, so every task should be there;
            # one that isn't has nothing left to acknowledge
            existing_tasks = set(
                Task.objects.filter(id__in=[row["task_id"] for row in rows]).values_list("id", flat=True)
            )
            existing_users = set(
                User.objects.filter(
                    pk__in=[row["acknowledged_by_id"] for row in rows if row["acknowledged_by_id"]]
                ).values_list("pk", flat=True)
            )
            rows = [row for row in rows if row["task_id"] in existing_tasks]
            for row in rows:
                if row["acknowledged_by_id"] not in existing_users:
                    row["acknowledged_by_id"] = None
            TaskAcknowledgement.objects.bulk_create([TaskAcknowledgement(**row) for row in rows], ignore_conflicts=True)
            for row in rows:
                _restore_timestamp(TaskAcknowledgement, {"task_id": row["task_id"]}, "acknowledged_at", row)


class Migration(migrations.Migration):
    dependencies = [
        ("task_monitor", "0001_initial"),
        ("django_q", "__first__"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(copy_from_tufts_local, migrations.RunPython.noop),
    ]
