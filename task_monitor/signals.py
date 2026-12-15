# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Signals task_monitor sends, for a site's own code to act on."""

from django.dispatch import Signal

# Sent, with sender=TaskAcknowledgement, after acknowledgements are added or removed: anything a
# site builds on which failures still need attention (Tufts' alerts) can refresh at once.
acknowledgements_changed = Signal()
