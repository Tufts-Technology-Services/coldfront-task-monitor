# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""
Combined urlconf for tests that render a task_monitor page: common/base.html's navbar reverses
ColdFront's own URL names, and task_monitor's templates reverse its own. In production a site mounts
task_monitor's urls beside ColdFront's. Use `@pytest.mark.urls("task_monitor.tests.urls")`.
"""

from django.urls import include, path

urlpatterns = [
    path("", include("coldfront.config.urls")),
    path("", include("task_monitor.urls")),
]
