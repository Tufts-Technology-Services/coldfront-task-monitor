# coldfront-task-monitor

A ColdFront plugin (Django app `task_monitor`) that shows administrators the django-q background tasks
behind ColdFront: what is running or queued, what each piece of work started, and what failed.

Until 0.1.0 this was part of Tufts' `tufts_local` app
([tufts-coldfront-plugins](https://github.com/Tufts-Technology-Services/tufts-coldfront-plugins));
the plan for it is that repo's `docs/task-runs-plan.md`. Records of the background work each admin
action started, an audit trail, come next.

## What it provides

- **The task report** (`task-report/`), for superusers and staff. Each task and every task it queued
  are one **run**, one row that opens to show the rest. Running and queued tasks are shown too, from
  coldfront-utils' markers, along with recurring schedules and retries waiting to run. It filters by
  name or function, plugin, when the run started and its state, and refreshes itself every few seconds.
- **Acknowledging failures.** A failed task needs attention until someone acknowledges it: one at a
  time, a whole run, or every unacknowledged failure at once.
- **Ignore rules** (`IgnoredTask`, in the Django admin): a task-name prefix or group id whose runs the
  report leaves out, unless they hold a failure that still needs attention.
- **The task queue indicator**: whether the broker is reachable and a cluster is working it.
- **Cleanup by age**: `prune_task_runs` deletes whole runs once their newest task is older than
  `TASK_RETENTION_DAYS`, keeping any run with an unacknowledged failure.
- **`dump_tasks`**, to archive task rows to JSON.

## Requirements

- ColdFront 1.1.9 or later, which provides htmx and `django_htmx`.
- [coldfront-utils](https://github.com/Tufts-Technology-Services/coldfront-utils)' `task_context` app,
  installed, with its middleware. It groups each task with the tasks it queues into a run, and keeps
  the markers for queued and running tasks.
- django-q2 on a Redis broker. With another broker, queued and running tasks can't be shown.
- django-q's `save_limit` set to 0, so django-q keeps every task and `prune_task_runs` deletes them a
  whole run at a time. Any other value deletes tasks one at a time and splits runs apart;
  coldfront-utils' check `coldfront_utils.task_context.W001` warns about it.

## Installation

1. Add both apps to `INSTALLED_APPS`:

   ```python
   INSTALLED_APPS += ["coldfront_utils.task_context", "task_monitor"]
   ```

2. Mount the URLs beside ColdFront's, e.g. in `local_urls.py`:

   ```python
   urlpatterns.append(path("plugins/", include("task_monitor.urls")))
   ```

3. Run `migrate`. On a site that had Tufts' `tufts_local` app, migration `0002` copies its ignore
   rules and acknowledgements.
4. Schedule the cleanup: in the Django admin under Django Q, Scheduled tasks, add func
   `task_monitor.cleanup.prune_task_runs`, schedule type Daily, at a quiet hour. Run
   `manage.py prune_task_runs --dry-run` first to see what the first run would delete.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `TASK_RECENT_WINDOW_HOURS` | 24 | How far back counts as recent: the first period in the task report's counts, and the window a site's alerts can use for recent failures. A whole number of hours, at least 1. |
| `TASK_FAILURE_ALERT_DAYS` | 7 | How far back a site's alerts count older unacknowledged failures. A whole number of days, at least 1, or `None` for no limit. |
| `TASK_RETENTION_DAYS` | 90 | How many days a run is kept after its newest task stopped. A whole number of days, at least 1. Runs with an unacknowledged failure are kept regardless. |

All three are read on every use. The system checks `task_monitor.E001` to `E003` reject bad values, so
a typo stops `manage.py check` and `migrate`.

## For a site's own code

- `task_monitor.failures`: `unacknowledged_failures()` and `failures_between(since, before)`, the
  failures that still need attention, less ignored ones. Tufts builds its alerts on these.
- `task_monitor.queue_health.get_task_queue_health()`: the broker and cluster state the indicator
  shows.
- `task_monitor.signals.acknowledgements_changed`, sent with `sender=TaskAcknowledgement` whenever
  acknowledgements are added or removed, so anything built on the failures can refresh at once.
- `task_monitor.views.may_view_task_pages(user)`: who the task pages are for (superusers and staff).

## Development

Uses [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run pre-commit install
uv run pytest
uv run ruff check
uv run ruff format --check
```

CI runs the lint and format checks and the tests on Python 3.12 and 3.13.

## License

AGPL-3.0-or-later, matching ColdFront; see [LICENSE](LICENSE).
