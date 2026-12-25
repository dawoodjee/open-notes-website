"""Visits to this website, as daily totals.

The audience app (github.com/dawoodjee/audience) counts them, one row for each
visit without a name or an ID, on this same site. Here they are added up into
`Notes Daily Total`, where the numbers page, Desk and Insights look. Without that
app this website counts nobody.
"""

from collections import Counter
from datetime import timedelta

import frappe
from frappe.utils import getdate, today

from open_notes_website.numbers.totals import replace

# The buttons the numbers page is about. on_analytics.html gives them these names.
CLICKS = ("Web", "Android", "iOS", "Copy install line", "Source Code", "Contribute", "Reach out", "Version")


@frappe.whitelist(allow_guest=True, methods=["POST"])
def ignored(**kwargs):
	"""Stands in for the addresses Builder's fingerprinting script reports to."""


def key(name: str) -> str:
	"""A raw Redis key. frappe.cache's own are dropped when the site's cache is cleared, on every deploy."""
	return f"notes-numbers|{frappe.local.site}|{name}"


def add_up():
	"""Every hour. A day goes by the visitor's clock, so it can be tomorrow here, or still yesterday."""
	if "audience" not in frappe.get_installed_apps():
		return
	for ago in (-1, 0, 1):
		day = getdate(today()) - timedelta(days=ago)
		replace(day, "visits", totals_of(day))
	frappe.db.commit()  # nosemgrep: a scheduled job


def totals_of(day) -> Counter:
	found = Counter()
	for visit in frappe.db.get_all(
		"Audience Visit",
		{"site": "Notes", "day": day},
		["pages_seen", "first_today", "source", "campaign", "new_clicks"],
	):
		for page in (visit.pages_seen or "/").split("|"):
			found["visits", page.strip("/") or "/"] += 1
		if visit.first_today:
			found["visitors", ""] += 1
			found["source", visit.source or "Direct"] += 1
			if visit.campaign:
				found["campaign", visit.campaign] += 1
		for name in (visit.new_clicks or "").split("|"):
			if name in CLICKS:
				found["clicks", name] += 1
	return found
