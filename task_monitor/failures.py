# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""
Which finished django-q tasks still need someone's attention.

A failure needs attention until someone acknowledges it on the task report
(models.TaskAcknowledgement), unless it matches the admin-maintained ignore list
(models.IgnoredTask). The task pages and the alerts list share these rules, so the
counts on the task pages explain any alert built on them rather than contradict it.
"""

from django_q.models import Task

from coldfront.core.utils.common import import_from_settings

from task_monitor.models import IgnoredTask

# how many hours back counts as recent, unless TASK_RECENT_WINDOW_HOURS says otherwise: failures
# this recent raise the critical alert, and the task summary lists these tasks in full
DEFAULT_RECENT_WINDOW_HOURS = 24

# how far back the warning alert looks for older failures, unless TASK_FAILURE_ALERT_DAYS says
# otherwise. Without a limit, failures nobody will ever answer -- such as those left over from
# a migration -- would keep the alert up forever. Older ones are still on the task report.
DEFAULT_FAILURE_ALERT_DAYS = 7


def ignore_rules():
    """
    The admin-maintained ignore list, as (name prefixes, group ids).

    Blank patterns are dropped: a '' prefix would match every task and silently empty
    the whole report.
    """
    names = []
    groups = []
    for rule in IgnoredTask.objects.all():
        pattern = (rule.pattern or "").strip()
        if not pattern:
            continue
        if rule.field == IgnoredTask.GROUP:
            groups.append(pattern)
        else:
            names.append(pattern)
    return names, groups


def is_ignored(name, group, ignored_names, ignored_groups):
    name = (name or "").lower()
    group = (group or "").lower()
    if group and any(group == pattern.lower() for pattern in ignored_groups):
        return True
    return bool(name) and any(name.startswith(pattern.lower()) for pattern in ignored_names)


def exclude_ignored(tasks, ignored_names, ignored_groups):
    for pattern in ignored_names:
        tasks = tasks.exclude(name__istartswith=pattern)
    for pattern in ignored_groups:
        tasks = tasks.exclude(group__iexact=pattern)
    return tasks


def unacknowledged_failures():
    """Failed tasks nobody has acknowledged, less the ignored ones."""
    tasks = exclude_ignored(Task.objects.all(), *ignore_rules())
    return tasks.filter(success=False, acknowledgement__isnull=True)


def failures_between(since=None, before=None):
    """Unacknowledged failures that finished at or after `since` and before `before`, either open."""
    failures = unacknowledged_failures()
    if since is not None:
        failures = failures.filter(stopped__gte=since)
    if before is not None:
        failures = failures.filter(stopped__lt=before)
    return failures


def recent_window_hours():
    """TASK_RECENT_WINDOW_HOURS, read on every use, so a settings change needs no code change."""
    return import_from_settings("TASK_RECENT_WINDOW_HOURS", DEFAULT_RECENT_WINDOW_HOURS)


def failure_alert_days():
    """
    TASK_FAILURE_ALERT_DAYS: how many days back the warning alert counts failures, or None
    for no limit. Read on every check, so a settings change needs no code change.
    """
    return import_from_settings("TASK_FAILURE_ALERT_DAYS", DEFAULT_FAILURE_ALERT_DAYS)
