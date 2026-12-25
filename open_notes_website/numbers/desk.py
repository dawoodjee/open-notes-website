"""What the "Notes Numbers" page in Desk asks for. System Managers only.

The sums are in story.py. Desk's own ready-made charts would draw a day without
an answer as zero, and accounts are a level, not an event: one day the sync
server didn't answer would look like everybody left. `levels` carries the last
known number forward instead.
"""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import format_date, getdate, today

from open_notes_website.numbers.app_story import STAYS
from open_notes_website.numbers.story import GAPS, in_range, story
from open_notes_website.numbers.totals import TABLE, between, first_day

NOT_KNOWN = "–"


@frappe.whitelist()
def summary():
	frappe.only_for("System Manager")
	found = story(30)
	return {"fit": found["fit"], "late": found["late"], "gaps": GAPS, "counting_since": found["counting_since"]}


# ─── One figure ────────────────────────────────────────────────────────────

# A share is written beside the figure: "3 (23%)" or "1 of 8".
SHARES = {"chose": "chose_rate", "signups": "signups_rate", "with_note": "note_rate", "with_5_notes": "five_rate"}
FIGURES = (
	"visitors", "chose", "downloads", "signups", "accounts", "with_note", "with_5_notes",
	"active_1", "active_7", "active_30", "stayed_28", "quiet", "leaving", "deleted",
)  # fmt: skip
# From people who share weekly counts: what stands behind each figure.
APP_FIGURES = {
	"app_devices": lambda app: app["devices"],
	"app_month": lambda app: app["month"],
	"app_per_day": lambda app: app["per_day"],
	"app_signed_out": lambda app: app["signed_out"] and f"{app['signed_out']} ({app['signed_out_rate']}%)",
	**{
		f"app_stay_{weeks}": lambda app, at=place: percent(app["stays"][at]["rate"])
		for place, weeks in enumerate(STAYS)
	},
}


def percent(rate) -> str | None:
	return None if rate is None else f"{rate}%"


@frappe.whitelist()
def card(filters: str | dict | None = None) -> str:
	frappe.only_for("System Manager")
	name = (frappe.parse_json(filters) or {}).get("show")
	if name in APP_FIGURES:
		app = story(30)["app"]
		value = APP_FIGURES[name](app) if app["since"] else None
		return NOT_KNOWN if value is None else str(value)
	if name not in FIGURES:
		frappe.throw(_("There is no such number."))
	found = story(30)
	value = found[name]
	if name == "downloads":
		value = value and value["total"]
	if name == "signups" and not found["has_accounts"]:
		value = None
	if value is None:
		return NOT_KNOWN
	if name == "stayed_28":
		return _("{0} of {1}").format(value, found["older_than_28"])
	share = found.get(SHARES.get(name))
	return f"{value} ({share}%)" if share is not None else str(value)


# ─── A list with bars ──────────────────────────────────────────────────────

APP_LISTS = {"app_time": "time", "app_used": "used", "app_notes": "notes", "app_versions": "versions", "app_on": "on"}


@frappe.whitelist()
def ranked(show: str) -> list[tuple[str, int]]:
	"""Names with counts, last 30 days. Desk's own bar charts cut the names off."""
	frappe.only_for("System Manager")
	if show == "path":
		return path()
	if show in APP_LISTS:
		return [(item["name"], item["count"]) for item in story(30)["app"].get(APP_LISTS[show]) or []]
	measure = {"sources": "source", "campaigns": "campaign", "buttons": "clicks"}.get(show)
	if not measure:
		frappe.throw(_("There is no such list."))
	end = getdate(today())
	return list(between(measure, end - timedelta(days=29), end).items())[:8]


def path() -> list[tuple[str, int]]:
	found = story(30)
	steps = [(_("Visitors"), found["visitors"]), (_("Chose Web, Android or iOS"), found["chose"])]
	if found["downloads"]:
		ever = found["downloads"]["ever"]
		steps.append((_("Downloads, ever") if ever else _("Downloads"), found["downloads"]["total"]))
	if found["has_accounts"]:
		steps.append((_("Signed up"), found["signups"]))
	return steps


# ─── One graph ─────────────────────────────────────────────────────────────


def chart(filters: str | dict | None = None) -> dict:
	frappe.only_for("System Manager")
	filters = frappe.parse_json(filters) or {}
	draw = CHARTS.get(filters.get("show"))
	if not draw:
		frappe.throw(_("There is no such chart."))
	end = getdate(today())
	days = in_range(filters.get("days"))
	return draw(end - timedelta(days=days - 1), end)


def lines(days: list, **series) -> dict:
	return {
		"labels": [format_date(day, "d MMM") for day in days],
		"datasets": [{"name": name, "values": values} for name, values in series.items()],
		# Without this the scale starts at the lowest day, and small changes look big.
		"yMarkers": [{"label": "", "value": 0}],
	}


def visitors(start, end):
	# Before the first day counted there is nothing to draw, not a row of zeros.
	since = first_day("visits")
	if not since:
		return lines([])
	days = every_day(max(start, since), end)
	rows = by_day("visitors", days[0] if days else end, end)
	return lines(days, **{_("Visitors"): [rows.get(day, 0) for day in days]})


def active(start, end):
	named = {"active_1": _("That day"), "active_7": _("Last 7 days"), "active_30": _("Last 30 days")}
	since = first_day("active_7")
	if not since:
		return lines([])
	days = every_day(max(start, since), end)
	return lines(days, **{label: levels(name, days) for name, label in named.items()})


def weeks(start, end):
	shown = [week for week in reversed(story(30)["weeks"]) if week["joined"] is not None]
	if not shown:
		return {}  # Desk then writes "No Data" instead of an empty frame
	return {
		"labels": [week["week"] for week in shown],
		"datasets": [
			{"name": _("Signed up"), "values": [week["joined"] for week in shown]},
			{"name": _("Still active"), "values": [week["active"] for week in shown]},
		],
	}


def app_weeks(start, end):
	shown = story(30)["app"].get("weeks")
	if not shown:
		return {}
	return {
		"labels": [week["week"] for week in shown],
		"datasets": [{"name": _("Devices"), "values": [week["devices"] for week in shown]}],
	}


CHARTS = {"visitors": visitors, "active": active, "weeks": weeks, "app_weeks": app_weeks}


def every_day(start, end) -> list:
	return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def by_day(measure: str, start, end) -> dict:
	rows = frappe.db.sql(
		f"select day, sum(total) from `tab{TABLE}` where measure = %s and day between %s and %s group by day",
		(measure, start, end),
	)
	return {day: int(total) for day, total in rows}


def levels(measure: str, days: list) -> list[int]:
	if not days:
		return []
	known = by_day(measure, first_day(measure), days[-1])
	last = next((known[day] for day in sorted(known, reverse=True) if day <= days[0]), 0)
	values = []
	for day in days:
		last = known.get(day, last)
		values.append(last)
	return values
