# SPDX-FileCopyrightText: (C) 2026 Tufts Technology Services (TTS)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from django import forms


class TaskFilterForm(forms.Form):
    """The task report's filters. Every one matches whole runs: see views/report.py."""

    STARTED_CHOICES = [
        ("24h", "Last 24 hours"),
        ("7d", "Last 7 days"),
        ("30d", "Last 30 days"),
        ("any", "Any time"),
    ]
    STATE_CHOICES = [
        ("", "All"),
        ("in_flight", "Running or queued"),
        ("waiting", "Waiting to retry"),
        ("failed", "Has a failure"),
        ("unacknowledged", "Unacknowledged failure"),
        ("acknowledged", "Acknowledged failure"),
        ("success", "Success"),
    ]
    SHOW_CHOICES = [("runs", "Runs, folded"), ("tasks", "Every task, one per row")]

    search = forms.CharField(
        max_length=100,
        required=False,
        label="Search",
        widget=forms.TextInput(attrs={"placeholder": "Name or function"}),
    )
    # free text, so a poll can check it without the list of plugins; the page offers the list
    plugin = forms.CharField(max_length=100, required=False, label="Plugin", widget=forms.Select)
    started = forms.ChoiceField(choices=STARTED_CHOICES, required=False, label="Started")
    state = forms.ChoiceField(choices=STATE_CHOICES, required=False, label="State")
    show = forms.ChoiceField(choices=SHOW_CHOICES, required=False, label="Show")

    def __init__(self, *args, plugins=(), **kwargs):
        super().__init__(*args, **kwargs)
        plugins = list(plugins)
        # one a link asked for stays selected, so the dropdown never reads All while filtering
        asked = (self.data.get("plugin") or "").strip()
        if asked and asked not in plugins:
            plugins.append(asked)
        self.fields["plugin"].widget.choices = [("", "All"), *((plugin, plugin) for plugin in sorted(plugins))]

    def clean_search(self):
        return self.cleaned_data["search"].strip()

    def clean_plugin(self):
        return self.cleaned_data["plugin"].strip()
