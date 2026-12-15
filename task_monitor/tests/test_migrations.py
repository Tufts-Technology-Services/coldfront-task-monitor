# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Migration 0002: copying the ignore rules and acknowledgements from tufts_local's tables, where they exist."""

import datetime
import importlib
from types import SimpleNamespace

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone

from task_monitor.models import IgnoredTask, TaskAcknowledgement

copy_migration = importlib.import_module("task_monitor.migrations.0002_copy_from_tufts_local")

# tufts_local's tables as its migrations 0001 and 0002 made them
LEGACY_TABLES = [
    """CREATE TABLE tufts_local_ignoredtask (
        id integer PRIMARY KEY AUTOINCREMENT, field varchar(5) NOT NULL, pattern varchar(100) NOT NULL,
        reason varchar(255) NOT NULL, created datetime NOT NULL)""",
    """CREATE TABLE tufts_local_taskacknowledgement (
        id integer PRIMARY KEY AUTOINCREMENT, acknowledged_at datetime NOT NULL, reason varchar(255) NOT NULL,
        acknowledged_by_id integer NULL, task_id varchar(32) NOT NULL UNIQUE)""",
]


@pytest.fixture
def legacy_tables(db):
    with connection.cursor() as cursor:
        for statement in LEGACY_TABLES:
            cursor.execute(statement)
    yield
    with connection.cursor() as cursor:
        cursor.execute("DROP TABLE tufts_local_ignoredtask")
        cursor.execute("DROP TABLE tufts_local_taskacknowledgement")


def run_copy():
    # all it uses of the schema editor is its connection; SQLite won't open a real one inside a test's transaction
    copy_migration.copy_from_tufts_local(apps, SimpleNamespace(connection=connection))


def insert(table, **row):
    columns = ", ".join(row)
    placeholders = ", ".join(["%s"] * len(row))
    with connection.cursor() as cursor:
        cursor.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", list(row.values()))


def test_without_tufts_local_tables_it_copies_nothing(db):
    run_copy()

    assert not IgnoredTask.objects.exists()
    assert not TaskAcknowledgement.objects.exists()


def test_copies_the_ignore_rules(legacy_tables):
    created = timezone.now() - datetime.timedelta(days=30)
    insert("tufts_local_ignoredtask", field="name", pattern="user_context_", reason="page lookups", created=created)
    insert("tufts_local_ignoredtask", field="group", pattern="starfish", reason="", created=created)

    run_copy()

    rules = {(rule.field, rule.pattern, rule.reason, rule.created) for rule in IgnoredTask.objects.all()}
    assert rules == {("name", "user_context_", "page lookups", created), ("group", "starfish", "", created)}


def test_copies_the_acknowledgements_with_who_and_when(legacy_tables, add_task):
    task = add_task(success=False)
    admin = get_user_model().objects.create(username="rdms_admin")
    when = timezone.now() - datetime.timedelta(days=3)
    insert(
        "tufts_local_taskacknowledgement",
        task_id=task.id,
        acknowledged_by_id=admin.pk,
        acknowledged_at=when,
        reason="known outage",
    )

    run_copy()

    (acknowledgement,) = TaskAcknowledgement.objects.all()
    assert (acknowledgement.task_id, acknowledgement.acknowledged_by, acknowledgement.reason) == (
        task.id,
        admin,
        "known outage",
    )
    # auto_now_add would otherwise stamp the copy with today
    assert acknowledgement.acknowledged_at == when


def test_an_acknowledgement_by_a_deleted_user_is_kept(legacy_tables, add_task):
    task = add_task(success=False)
    insert(
        "tufts_local_taskacknowledgement",
        task_id=task.id,
        acknowledged_by_id=None,
        acknowledged_at=timezone.now(),
        reason="",
    )

    run_copy()

    assert TaskAcknowledgement.objects.get().acknowledged_by is None


def test_an_acknowledgement_whose_task_is_gone_is_skipped(legacy_tables):
    insert(
        "tufts_local_taskacknowledgement",
        task_id="f" * 32,
        acknowledged_by_id=None,
        acknowledged_at=timezone.now(),
        reason="",
    )

    run_copy()

    assert not TaskAcknowledgement.objects.exists()
