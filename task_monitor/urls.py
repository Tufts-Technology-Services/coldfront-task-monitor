# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from django.urls import path

from task_monitor import views

urlpatterns = [
    path("task-report/", views.task_report, name="task-report"),
    # django-q task ids are 32-character strings, not integers
    path("task-acknowledge/<str:task_id>/", views.acknowledge_task, name="task-acknowledge"),
    path("task-acknowledge-bulk/", views.acknowledge_tasks_in_bulk, name="task-acknowledge-bulk"),
    # a run's key: its top task's id, or a chain's group
    path("task-acknowledge-run/<str:run_key>/", views.acknowledge_run, name="task-acknowledge-run"),
    path("task-unacknowledge/<str:task_id>/", views.unacknowledge_task, name="task-unacknowledge"),
]
