"""Is Notes working? The answer, worked out from the daily totals.

The numbers page and Desk both read it from here, so they can't disagree.
"""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import format_date, get_datetime, getdate, now_datetime, today

from open_notes_website.numbers.fetch import heard_key
from open_notes_website.numbers.totals import as_of, between, first_day

RANGES = (7, 30, 90)
CHOICES = ("Web", "Android", "iOS")

# Below this, a percentage is about a handful of people, not about the product.
ENOUGH_ACCOUNTS = 30
ENOUGH_GROWN = 10

GAPS = (
	"People who never sign in: whether they use Notes, stay or leave.",
	"Opens of the web app. We see the click on Web, not what follows.",
	"Whether a download is a new person, an update or one of our tests.",
	"Whether a visitor came back on another day. Each day starts from nothing.",
	"Which visit led to which sign-up. We compare totals, never people.",
	"Your own accounts are in these numbers. Your visits aren't, while you're signed in here.",
)


def in_range(days) -> int:
	days = frappe.utils.cint(days)
	return days if days in RANGES else 30


def story(days: int) -> dict:
	end = getdate(today())
	start = end - timedelta(days=days - 1)
	before_end = start - timedelta(days=1)
	before = before_end - timedelta(days=days - 1)
	counting_since = first_day("visits")
	# A half-counted period would make any growth look bigger than it is.
	can_compare = bool(counting_since and counting_since <= before)

	def happened(measure, only=None):
		now = between(measure, start, end)
		then = between(measure, before, before_end)
		pick = lambda found: sum(n for d, n in found.items() if only is None or d in only)
		return pick(now), pick(then)

	visitors, visitors_before = happened("visitors")
	chose, chose_before = happened("clicks", CHOICES)
	signups, signups_before = happened("signups")
	clicks = between("clicks", start, end)

	levels = {
		name: (found or {}).get("")
		for name in (
			"accounts", "with_note", "with_5_notes", "active_1", "active_7", "active_30",
			"quiet", "older_than_28", "stayed_28", "leaving", "deleted",
		)
		for found in [as_of(name, end)]
	}  # fmt: skip
	active_before = (as_of("active_7", end - timedelta(days=7)) or {}).get("")

	return {
		"title": _("Numbers"),
		"period": f"{format_date(start, 'd MMM')} – {format_date(end, 'd MMM yyyy')}",
		"counting_since": format_date(counting_since, "d MMMM yyyy") if counting_since else None,
		"can_compare": can_compare,
		"visitors": visitors,
		"visitors_change": change(visitors, visitors_before) if can_compare else None,
		"sources": bars(between("source", start, end)),
		"campaigns": bars(between("campaign", start, end)),
		"clicks": bars({name: clicks[name] for name in clicks if name not in CHOICES}),
		"chosen": [{"name": name, "count": clicks.get(name, 0)} for name in CHOICES],
		"chose": chose,
		"chose_change": change(chose, chose_before) if can_compare else None,
		"chose_rate": rate(chose, visitors),
		"downloads": downloads(start, end),
		"signups": signups,
		# Sign-ups are dated by the sync server, from long before the page existed.
		"signups_change": change(signups, signups_before),
		"signups_rate": rate(signups, visitors) if counting_since and counting_since <= start else None,
		"has_accounts": levels["accounts"] is not None,
		**levels,
		"active_change": change(levels["active_7"], active_before) if active_before is not None else None,
		"note_rate": rate(levels["with_note"], levels["accounts"]),
		"five_rate": rate(levels["with_5_notes"], levels["accounts"]),
		"weeks": weeks(end),
		"fit": fit(levels),
		"late": late_sources(),
	}


def rate(part, whole) -> int | None:
	return round(100 * part / whole) if part is not None and whole else None


def change(now, then) -> str | None:
	if not then:
		return None
	percent = round(100 * (now - then) / then)
	return _("same as before") if percent == 0 else f"{'+' if percent > 0 else '−'}{abs(percent)}%"


def bars(found: dict[str, int], most=6) -> list[dict]:
	top = max(found.values(), default=0)
	return [{"name": n, "count": c, "width": max(2, round(100 * c / top))} for n, c in list(found.items())[:most]]


def downloads(start, end) -> dict | None:
	"""GitHub only says how many there have ever been, so a period is a difference."""
	now = as_of("downloads", end)
	if now is None:
		return None
	then = as_of("downloads", start - timedelta(days=1))
	ever = then is None
	each = {name: max(0, now.get(name, 0) - (0 if ever else then.get(name, 0))) for name in now}
	return {"total": sum(each.values()), "each": each, "ever": ever}


def weeks(end) -> list[dict]:
	joined, active = as_of("week_joined", end) or {}, as_of("week_active", end) or {}
	hidden = as_of("week_hidden", end) or {}
	rows = [
		{"week": format_date(week, "d MMM"), "key": week, "joined": n, "active": active.get(week, 0), "rate": rate(active.get(week, 0), n)}
		for week, n in joined.items()
	]
	rows += [{"week": format_date(week, "d MMM"), "key": week, "joined": None} for week in hidden]
	return sorted(rows, key=lambda row: row["key"], reverse=True)


def fit(levels) -> dict:
	"""One honest sentence. The 20% and 40% lines are rules of thumb, not science."""
	accounts, grown, stayed = levels["accounts"], levels["older_than_28"], levels["stayed_28"]
	if accounts is None:
		return {"word": _("Not known yet"), "why": _("The sync server hasn't answered yet.")}
	if accounts < ENOUGH_ACCOUNTS or (grown or 0) < ENOUGH_GROWN:
		return {
			"word": _("Too early to tell"),
			"why": _("{0} accounts so far, {1} of them older than four weeks. An answer needs at least {2} accounts, {3} of them that old.").format(
				accounts, grown or 0, ENOUGH_ACCOUNTS, ENOUGH_GROWN
			),
		}
	stay = rate(stayed, grown)
	word = _("Yes, people stay") if stay >= 40 else _("Getting there") if stay >= 20 else _("Not yet")
	return {
		"word": word,
		"why": _("{0}% of people who signed up more than four weeks ago opened Notes in the last seven days. From 40% is strong, under 20% is weak.").format(stay),
	}


def late_sources() -> list[str]:
	notes = []
	for source, name in (("GitHub", _("GitHub")), ("the sync server", _("the sync server"))):
		heard = frappe.db.get_global(heard_key(source))
		if not heard:
			notes.append(_("Nothing from {0} yet.").format(name))
		elif now_datetime() - get_datetime(heard) > timedelta(hours=30):
			notes.append(_("Last heard from {0} on {1}, so those numbers are old.").format(name, format_date(heard, "d MMMM")))
	return notes
