# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""
Deleting old django-q task rows, a whole run at a time.

django-q keeps every task (save_limit 0 on the hosts): its own SAVE_LIMIT prunes single rows, which
would leave a run's children without their parent. So runs are pruned here instead, by age: a run
whose newest task stopped more than TASK_RETENTION_DAYS ago is deleted with every task in it, unless
it holds a failure still needing attention (task_failures.unacknowledged_failures: not acknowledged,
and not matched by an ignore rule). Runs are the task report's (task_runs): a top-level task and
everything beneath it, or a headless run's tasks.

dump_tasks can archive rows first, if wanted.
"""

import datetime
import re
from collections import defaultdict

from coldfront_utils.tasks import build_task_result
from django.core.exceptions import ImproperlyConfigured
from django.template.defaultfilters import pluralize
from django.utils import timezone
from django_q.models import Task

from coldfront.core.utils.common import import_from_settings

from task_monitor.failures import unacknowledged_failures
from task_monitor.runs import HEADLESS_GROUP_PATTERN, MAX_DEPTH

_HEADLESS_GROUP = re.compile(HEADLESS_GROUP_PATTERN)

# how many days a run is kept after its newest task stopped, unless TASK_RETENTION_DAYS says otherwise
DEFAULT_RETENTION_DAYS = 90

# how many task ids go in each DELETE, to stay under databases' limits on query parameters
DELETE_BATCH = 500


def task_retention_days():
    """TASK_RETENTION_DAYS, read on every use: a whole number of at least 1, 90 by default.

    Raises ImproperlyConfigured for anything else, so a bad setting deletes nothing.
    """
    days = import_from_settings("TASK_RETENTION_DAYS", DEFAULT_RETENTION_DAYS)
    # bool is an int to Python, and True would mean a day
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ImproperlyConfigured(f"TASK_RETENTION_DAYS must be a whole number of days, at least 1, not {days!r}")
    return days


def tasks_by_run():
    """Every task's id and when it stopped, by the key of the run it's in, as task_runs groups them.

    A task's parent is the task whose id is its group; the top of its run is the first task up with no
    parent row. Its run's key is that task's group if the group looks like a headless run's, otherwise
    its id. Tasks in a loop of groups, which task_context can't make, belong to no run, so they're kept.
    """
    rows = list(Task.objects.values_list("id", "group", "stopped"))
    group_of = {task_id: group for task_id, group, _ in rows}
    runs = defaultdict(list)
    for task_id, _, stopped in rows:
        top = task_id
        for _ in range(MAX_DEPTH):
            if group_of[top] not in group_of:
                break
            top = group_of[top]
        else:
            continue
        group = group_of[top]
        key = group if group and _HEADLESS_GROUP.match(group) else top
        runs[key].append((task_id, stopped))
    return runs


def prune_task_runs(dry_run=False):
    """Delete the runs whose newest task stopped more than task_retention_days() ago, with every task in them,
    keeping those that hold an unacknowledged failure. For a daily Schedule.

    `dry_run` deletes nothing and reports what would go. The result counts the runs and tasks deleted (or
    that would be) and the old runs kept for their failures; counts only, since task names can hold usernames.
    """
    days = task_retention_days()
    cutoff = timezone.now() - datetime.timedelta(days=days)
    failing = set(unacknowledged_failures().values_list("id", flat=True))
    doomed, deleted_runs, kept_for_failures = [], 0, 0
    for tasks in tasks_by_run().values():
        if max(stopped for _, stopped in tasks) >= cutoff:
            continue
        if any(task_id in failing for task_id, _ in tasks):
            kept_for_failures += 1
            continue
        deleted_runs += 1
        doomed.extend(task_id for task_id, _ in tasks)
    if not dry_run:
        # acknowledgements go with their tasks (on_delete=CASCADE)
        for start in range(0, len(doomed), DELETE_BATCH):
            Task.objects.filter(id__in=doomed[start : start + DELETE_BATCH]).delete()
    verb = "Would delete" if dry_run else "Deleted"
    reason = (
        f"{verb} {len(doomed)} task{pluralize(len(doomed))} in {deleted_runs} run{pluralize(deleted_runs)} "
        f"older than {days} day{pluralize(days)}; kept {kept_for_failures} old run{pluralize(kept_for_failures)} "
        "with an unacknowledged failure."
    )
    return build_task_result(
        "successful",
        reason,
        {"runs": deleted_runs, "tasks": len(doomed), "kept_for_failures": kept_for_failures, "dry_run": dry_run},
    )
