# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from django.apps import apps


def test_app_is_installed():
    config = apps.get_app_config("task_monitor")
    assert config.name == "task_monitor"
    assert config.verbose_name == "Task monitor"
