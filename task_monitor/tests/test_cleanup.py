"""Phase 4 of docs/task-runs-plan.md: old task rows are deleted a whole run at a time.

A run goes when its newest task stopped more than TASK_RETENTION_DAYS ago (90 by default), with every
task beneath it, so nothing is left without its parent. A run holding a failure nobody has acknowledged
(and no ignore rule covers) is kept. A bad setting deletes nothing.
"""

from io import StringIO

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django_q.models import Task

from task_monitor.cleanup import DEFAULT_RETENTION_DAYS, prune_task_runs, task_retention_days
from task_monitor.models import IgnoredTask, TaskAcknowledgement

DAY = 24 * 60
OLD = 91 * DAY  # minutes ago: past the default 90 days
RECENT = 10 * DAY


def remaining():
    return set(Task.objects.values_list("id", flat=True))


def test_retention_defaults_to_90_days(settings):
    del settings.TASK_RETENTION_DAYS
    assert task_retention_days() == DEFAULT_RETENTION_DAYS == 90


def test_retention_comes_from_the_setting(settings):
    settings.TASK_RETENTION_DAYS = 30
    assert task_retention_days() == 30


@pytest.mark.parametrize("value", [0, -5, 1.5, "90", None, True])
def test_a_bad_retention_setting_is_refused(settings, value):
    settings.TASK_RETENTION_DAYS = value
    with pytest.raises(ImproperlyConfigured):
        task_retention_days()


@pytest.mark.parametrize("value", [0, "90"])
def test_a_bad_retention_setting_deletes_nothing(settings, add_task, value):
    settings.TASK_RETENTION_DAYS = value
    old = add_task(minutes_ago=OLD)

    with pytest.raises(ImproperlyConfigured):
        prune_task_runs()

    assert remaining() == {old.id}


def test_an_old_task_goes_and_a_recent_one_stays(add_task):
    add_task(minutes_ago=OLD)
    recent = add_task(minutes_ago=RECENT)

    prune_task_runs()

    assert remaining() == {recent.id}


def test_the_retention_setting_sets_the_age(settings, add_task):
    settings.TASK_RETENTION_DAYS = 5
    add_task(minutes_ago=6 * DAY)
    kept = add_task(minutes_ago=4 * DAY)

    prune_task_runs()

    assert remaining() == {kept.id}


def test_an_old_run_goes_with_everything_beneath_it(add_task):
    top = add_task(minutes_ago=OLD + 10)
    child = add_task(group=top.id, minutes_ago=OLD + 5)
    add_task(group=child.id, minutes_ago=OLD)

    prune_task_runs()

    assert remaining() == set()


def test_a_run_is_as_old_as_its_newest_task(add_task):
    # a run still getting retries isn't cut short
    top = add_task(minutes_ago=OLD)
    child = add_task(group=top.id, minutes_ago=RECENT)

    prune_task_runs()

    assert remaining() == {top.id, child.id}


def test_a_headless_run_goes_whole_or_not_at_all(add_task):
    old_run, kept_run = "a" * 32, "b" * 32
    add_task(group=old_run, minutes_ago=OLD + 5)
    add_task(group=old_run, minutes_ago=OLD)
    first = add_task(group=kept_run, minutes_ago=OLD)
    last = add_task(group=kept_run, minutes_ago=RECENT)

    prune_task_runs()

    assert remaining() == {first.id, last.id}


def test_tasks_in_a_category_group_are_runs_of_their_own(add_task):
    add_task(group="starfish", minutes_ago=OLD)
    recent = add_task(group="starfish", minutes_ago=RECENT)

    prune_task_runs()

    assert remaining() == {recent.id}


def test_an_old_run_with_an_unacknowledged_failure_stays(add_task):
    top = add_task(minutes_ago=OLD)
    failure = add_task(group=top.id, success=False, result="Traceback ...", minutes_ago=OLD)

    prune_task_runs()

    assert remaining() == {top.id, failure.id}


def test_an_old_run_whose_failure_was_acknowledged_goes(add_task):
    top = add_task(minutes_ago=OLD)
    failure = add_task(group=top.id, success=False, result="Traceback ...", minutes_ago=OLD)
    TaskAcknowledgement.objects.create(task=failure)

    prune_task_runs()

    assert remaining() == set()
    assert not TaskAcknowledgement.objects.exists()


def test_an_old_run_whose_failure_an_ignore_rule_covers_goes(add_task):
    # the same rule as the alerts: an ignored failure needs no one's attention
    IgnoredTask.objects.create(field=IgnoredTask.NAME, pattern="user_context_")
    add_task(name="user_context_jdoe01", success=False, result="Traceback ...", minutes_ago=OLD)

    prune_task_runs()

    assert remaining() == set()


def test_a_dry_run_deletes_nothing_and_says_what_would_go(add_task):
    top = add_task(minutes_ago=OLD)
    add_task(group=top.id, minutes_ago=OLD)
    add_task(success=False, result="Traceback ...", minutes_ago=OLD)
    before = remaining()

    result = prune_task_runs(dry_run=True)

    assert remaining() == before
    assert (result["runs"], result["tasks"], result["kept_for_failures"]) == (1, 2, 1)
    assert result["dry_run"] is True
    assert result["message"] == (
        "successful:Would delete 2 tasks in 1 run older than 90 days; kept 1 old run with an unacknowledged failure."
    )


def test_the_result_counts_what_was_deleted(add_task):
    add_task(minutes_ago=OLD)
    add_task(minutes_ago=OLD)

    result = prune_task_runs()

    assert (result["runs"], result["tasks"], result["kept_for_failures"]) == (2, 2, 0)
    assert result["message"] == (
        "successful:Deleted 2 tasks in 2 runs older than 90 days; kept 0 old runs with an unacknowledged failure."
    )


def test_deletes_more_tasks_than_one_batch(add_task, monkeypatch):
    monkeypatch.setattr("task_monitor.cleanup.DELETE_BATCH", 2)
    for _ in range(5):
        add_task(minutes_ago=OLD)

    prune_task_runs()

    assert remaining() == set()


def test_the_command_reports_and_can_dry_run(add_task):
    old = add_task(minutes_ago=OLD)
    out = StringIO()

    call_command("prune_task_runs", "--dry-run", stdout=out)

    assert remaining() == {old.id}
    assert "Would delete 1 task in 1 run older than 90 days" in out.getvalue()

    call_command("prune_task_runs", stdout=out)

    assert remaining() == set()
    assert "Deleted 1 task in 1 run" in out.getvalue()
