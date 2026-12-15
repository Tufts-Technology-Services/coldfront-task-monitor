# coldfront-task-monitor

A ColdFront plugin (Django app `task_monitor`) that shows administrators the django-q background tasks
behind ColdFront: what their actions started, whether it's still running, and what failed.

**Status:** being set up. The task report, task acknowledgements, ignore rules, queue health and the
age-based cleanup are moving here from Tufts' `tufts_local` plugin
([tufts-coldfront-plugins](https://github.com/Tufts-Technology-Services/tufts-coldfront-plugins));
the plan is that repo's `docs/task-runs-plan.md`, phase 5. Records of the background work each admin
action started (an audit trail) come after that.

## Requirements

- ColdFront 1.1.9 or later, which provides htmx and `django_htmx`.
- [coldfront-utils](https://github.com/Tufts-Technology-Services/coldfront-utils)' `task_context` app,
  installed, with its middleware. It groups each task with the tasks it queues into a run, and keeps
  markers for queued and running tasks.
- django-q2 on a Redis broker. With another broker, queued and running tasks can't be shown.

## Installation

Add both apps to `INSTALLED_APPS`:

```python
INSTALLED_APPS += ["coldfront_utils.task_context", "task_monitor"]
```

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
