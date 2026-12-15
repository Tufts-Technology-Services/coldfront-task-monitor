# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from django.apps import AppConfig


class TaskMonitorConfig(AppConfig):
    name = "task_monitor"
    verbose_name = "Task monitor"
    default_auto_field = "django.db.models.BigAutoField"
