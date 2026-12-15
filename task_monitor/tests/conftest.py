# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

import datetime
import uuid

import pytest
from django.utils import timezone
from django_q.models import Task

from task_monitor.tests.fakes import FakeBroker


@pytest.fixture(autouse=True)
def fake_broker(monkeypatch):
    """
    Every test gets an in-memory task broker: reachable, empty, no clusters.

    The test settings name no broker, so django-q would try Redis on localhost, and redis-py
    retries a refused connection for seconds -- on every render of a page with the queue panel.
    """
    broker = FakeBroker()
    monkeypatch.setattr("task_monitor.queue_health.get_broker", lambda: broker)
    return broker


@pytest.fixture(autouse=True)
def no_task_markers(monkeypatch):
    """No test reads coldfront_utils' in-flight markers from Redis: there's none, and redis-py retries.

    A test that wants markers patches task_monitor.runs' or the view's tasks_in_flight instead.
    """
    monkeypatch.setattr("coldfront_utils.task_context.markers.broker_connection", lambda: None)


@pytest.fixture
def add_task(db):
    """Make a finished django-q Task row. Ids are 32-hex, as django-q's are; times count back from now."""

    def make_task_row(
        task_id=None,
        *,
        group=None,
        name="",
        func="storage.tasks.create_share",
        success=True,
        result="done",
        minutes_ago=0,
        seconds=30,
    ):
        stopped = timezone.now() - datetime.timedelta(minutes=minutes_ago)
        return Task.objects.create(
            id=task_id or uuid.uuid4().hex,
            name=name or uuid.uuid4().hex[:12],
            func=func,
            group=group,
            started=stopped - datetime.timedelta(seconds=seconds),
            stopped=stopped,
            success=success,
            result=result,
        )

    return make_task_row
