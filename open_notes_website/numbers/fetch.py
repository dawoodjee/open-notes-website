"""Totals from the two places that already keep them: GitHub and the sync server.

If one of them doesn't answer, its last totals stay and the page shows how old
they are. A failure never turns into a zero.
"""

import frappe
import requests
from frappe.utils import now_datetime, today

from open_notes_website.numbers.totals import TABLE, put

RELEASES = "https://api.github.com/repos/dawoodjee/notes/releases"
PLATFORMS = {".apk": "Android", ".ipa": "iOS"}

# Counts the sync server answers with, by name. See the `notes` repo,
# supabase/migrations/20261223200000_product_totals.sql.
LEVELS = (
	"accounts",
	"with_note",
	"with_5_notes",
	"active_1",
	"active_7",
	"active_30",
	"quiet",
	"older_than_28",
	"stayed_28",
	"leaving",
	"deleted",
)


def fetch_all():
	for source, fetch in (("GitHub", downloads), ("the sync server", accounts)):
		try:
			fetched = fetch()
		except Exception as error:
			frappe.db.rollback()
			# Given a message, Frappe logs just that. Left to itself it logs every
			# value in play, and one of those is the sync server's secret.
			frappe.log_error(f"Numbers: {source} did not answer", f"{type(error).__name__}: {error}")
			continue
		if fetched:
			frappe.db.set_global(heard_key(source), str(now_datetime()))
		frappe.db.commit()  # nosemgrep: one source failing must not undo the other


def heard_key(source: str) -> str:
	return f"notes_numbers_heard_{frappe.scrub(source)}"


def downloads() -> bool:
	response = requests.get(RELEASES, params={"per_page": 100}, timeout=20)
	response.raise_for_status()
	totals = {name: 0 for name in PLATFORMS.values()}
	for release in response.json():
		for asset in release["assets"]:
			for ending, platform in PLATFORMS.items():
				if asset["name"].endswith(ending):
					totals[platform] += asset["download_count"]
	for platform, count in totals.items():
		put(today(), "downloads", platform, count)
	return True


def accounts() -> bool:
	url, secret = frappe.conf.get("notes_totals_url"), frappe.conf.get("notes_totals_secret")
	if not url or not secret:
		return False
	response = requests.post(url, headers={"x-numbers-secret": secret}, timeout=20)
	response.raise_for_status()
	answer = response.json()

	for name in LEVELS:
		put(today(), name, count=answer[name])
	# These are dated by the server, so they fill in the days before we started.
	for day, joined in answer["signups"].items():
		put(day, "signups", count=joined)
	# Weeks are only ever read as the latest answer.
	frappe.db.delete(TABLE, {"day": today(), "measure": ["in", ["week_joined", "week_active", "week_hidden"]]})
	for week in answer["weeks"]:
		if week["size"] is None:
			put(today(), "week_hidden", week["week"], 1)
		else:
			put(today(), "week_joined", week["week"], week["size"])
			put(today(), "week_active", week["week"], week["active"])
	return True
