# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""
System checks for task_monitor's settings: a typo stops `manage.py check` and `migrate` at deploy
time instead of breaking the task pages, or the cleanup, at run time.
"""

from django.core import checks
from django.core.exceptions import ImproperlyConfigured

from task_monitor.cleanup import task_retention_days
from task_monitor.failures import failure_alert_days, recent_window_hours


def _is_whole_number(value):
    # bool is an int subclass, and True would otherwise pass as 1
    return isinstance(value, int) and not isinstance(value, bool)


@checks.register()
def check_task_settings(app_configs, **kwargs):
    errors = []
    hours = recent_window_hours()
    if not (_is_whole_number(hours) and hours >= 1):
        errors.append(
            checks.Error(
                f"TASK_RECENT_WINDOW_HOURS must be a whole number of hours, at least 1, not {hours!r}.",
                id="task_monitor.E001",
            )
        )
    days = failure_alert_days()
    if days is not None and not (_is_whole_number(days) and days >= 1):
        errors.append(
            checks.Error(
                f"TASK_FAILURE_ALERT_DAYS must be a whole number of days, at least 1, or None, not {days!r}.",
                hint="None counts unacknowledged failures however old they are.",
                id="task_monitor.E002",
            )
        )
    try:
        task_retention_days()
    except ImproperlyConfigured as error:
        # task_retention_days holds the rule, so the cleanup and this check can't disagree
        errors.append(checks.Error(str(error), id="task_monitor.E003"))
    return errors
