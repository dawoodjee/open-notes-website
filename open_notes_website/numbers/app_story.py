"""Everyone who shares counts: what their weekly messages add up to.

They are the people who said yes, and probably the keener ones. Trust the
direction more than the figure.

Nothing here follows a device. "Did they stay?" compares two totals: how many
devices started in a week, and how many said "I started 4 weeks ago" four weeks
later.
"""

from datetime import date, timedelta

from frappe.utils import format_date

from open_notes_website.numbers.figures import bars, change, rate
from open_notes_website.numbers.totals import between, first_day

# In a smaller group a figure could be about someone you know.
ENOUGH = 5
STAYS = (1, 4, 8, 12)
# Stay rates look at this many starting weeks, so old versions stop counting.
STARTING_WEEKS = 12

WEEK = timedelta(weeks=1)
DAYS_EACH = {"1": 1, "2-3": 2.5, "4-5": 4.5, "6-7": 6.5}
IN_ORDER = {
	"app_time": ("under 5 min", "5-30 min", "30-120 min", "over 2 hours"),
	"app_notes": ("0", "1-4", "5-19", "20-99", "100+"),
}
NAMES = {"ios": "iPhone and iPad", "android": "Android", "web": "Web"}


def week_of(day: date) -> date:
	return day - timedelta(days=day.weekday())


def everyone(end: date) -> dict:
	since = first_day("app_devices")
	if not since:
		return {"since": None}
	this = week_of(end)
	# This week is still arriving, so the figures are about the last full one.
	last = this - WEEK
	found = {
		"since": since,
		"so_far": once("app_devices", this),
		"first_full_week": format_date(since + WEEK - timedelta(days=1), "d MMMM"),
		"stays": [stay(weeks, since, last) for weeks in STAYS],
		"weeks": by_week(since, last),
		**dict.fromkeys(
			(
				"week", "devices", "devices_change", "new", "back", "month", "month_name", "small", "per_day",
				"signed_out", "signed_out_rate", "time", "notes", "used", "versions", "on",
			)  # fmt: skip
		),
	}
	if last < since:
		return found

	devices, before = once("app_devices", last), once("app_devices", last - WEEK)
	month = last.replace(day=1)
	found |= {
		"week": f"{format_date(last, 'd MMM')} – {format_date(this - timedelta(days=1), 'd MMM')}",
		"devices": devices,
		"devices_change": change(devices, before),
		"new": between("app_started", last, last).get("this week", 0),
		"back": once("app_back", last),
		"month": sum(between("app_month", month, last).values()),
		"month_name": format_date(last, "MMMM yyyy"),
		"small": devices < ENOUGH,
	}
	if devices < ENOUGH:
		return found
	days = between("app_days", last, last)
	signed_out = between("app_sync", last, last).get("no", 0)
	return found | {
		"per_day": round(sum(DAYS_EACH.get(name, 0) * n for name, n in days.items()) / 7),
		"signed_out": signed_out,
		"signed_out_rate": rate(signed_out, devices),
		"time": ranked("app_time", last),
		"notes": ranked("app_notes", last),
		"used": ranked("app_used", last),
		"versions": ranked("app_version", last),
		"on": [{**item, "name": NAMES.get(item["name"], item["name"])} for item in ranked("app_on", last)],
	}


def once(measure: str, week: date) -> int:
	return sum(between(measure, week, week).values())


def ranked(measure: str, week: date) -> list[dict]:
	found = between(measure, week, week)
	if measure in IN_ORDER:
		found = {name: found[name] for name in IN_ORDER[measure] if name in found}
	return bars(found, most=10)


def stay(weeks: int, since: date, last: date) -> dict:
	"""Of the devices that started, how many opened Notes that many weeks later."""
	later = timedelta(weeks=weeks)
	newest = last - later
	oldest = max(since, newest - (STARTING_WEEKS - 1) * WEEK)
	found = {"weeks": weeks, "started": None, "returned": None, "rate": None, "known_on": None}
	if newest < since:
		return found | {"known_on": format_date(since + later + WEEK, "d MMMM")}
	started = between("app_started", oldest, newest).get("this week", 0)
	if started < ENOUGH:
		return found
	label = "1 week ago" if weeks == 1 else f"{weeks} weeks ago"
	returned = between("app_started", oldest + later, newest + later).get(label, 0)
	return found | {"started": started, "returned": returned, "rate": rate(returned, started)}


def by_week(since: date, last: date) -> list[dict]:
	weeks, week = [], max(since, last - 25 * WEEK)
	while week <= last:
		weeks.append({"week": format_date(week, "d MMM"), "devices": once("app_devices", week)})
		week += WEEK
	return weeks
