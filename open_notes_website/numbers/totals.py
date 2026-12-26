"""The one table behind the numbers page: a day, what was counted, how many.

Something new to count is a new row, not a new design. Sharing, for example,
becomes `shares`, `shared note opened` and `clicks · Get Notes`.
"""

import frappe
from frappe.utils import now_datetime

TABLE = "Notes Daily Total"


def _name(day, measure: str, detail: str) -> str:
	return f"{day}|{measure}|{detail}"[:140]


def add(day, measure: str, detail: str = "", count: int = 1, at=None):
	"""One more of something that happened that day. `at` is written in place of
	the time, where the time itself would say too much."""
	_write(day, measure, detail, count, "`total` + VALUES(`total`)", at or now_datetime())


def put(day, measure: str, detail: str = "", count: int = 0):
	"""How many there are, as of that day. Asking again replaces the answer."""
	_write(day, measure, detail, count, "VALUES(`total`)", now_datetime())


def replace(day, kind: str, found: dict[tuple[str, str], int]):
	"""Everything of one kind for one day, worked out again. These rows have names of
	their own, so they stand beside what was added in any other way."""
	frappe.db.delete(TABLE, {"day": day, "name": ["like", f"{kind} {day}|%"]})
	for (measure, detail), count in found.items():
		_write(day, measure, detail, count, "VALUES(`total`)", now_datetime(), f"{kind} {_name(day, measure, detail)}"[:140])


def _write(day, measure, detail, count, on_repeat, at, name=None):
	frappe.db.sql(
		f"""insert into `tab{TABLE}` (name, creation, modified, owner, modified_by, day, measure, detail, total)
		values (%s, %s, %s, 'Administrator', 'Administrator', %s, %s, %s, %s)
		on duplicate key update `total` = {on_repeat}, modified = VALUES(modified)""",
		(name or _name(day, measure, detail), at, at, day, measure, detail, int(count)),
	)


def between(measure: str, start, end) -> dict[str, int]:
	"""Totals by detail for things that happen, from `start` up to and including `end`."""
	rows = frappe.db.sql(
		f"""select detail, sum(total) from `tab{TABLE}`
		where measure = %s and day between %s and %s group by detail order by sum(total) desc, detail""",
		(measure, start, end),
	)
	return {detail: int(total) for detail, total in rows}


def as_of(measure: str, day) -> dict[str, int] | None:
	"""The last known answer on or before `day`, by detail. None when nothing was known yet."""
	last = frappe.db.sql(f"select max(day) from `tab{TABLE}` where measure = %s and day <= %s", (measure, day))[0][0]
	if not last:
		return None
	rows = frappe.db.sql(f"select detail, total from `tab{TABLE}` where measure = %s and day = %s", (measure, last))
	return {detail: int(total) for detail, total in rows}


def for_audience(since) -> list[tuple]:
	"""Everything but the visits, which that app has itself. Totals only, as they are here."""
	return frappe.db.sql(
		f"select day, measure, detail, total from `tab{TABLE}` where day >= %s and name not like %s order by day", (since, "visits %")
	)


def first_day(measure: str):
	return frappe.db.sql(f"select min(day) from `tab{TABLE}` where measure = %s", measure)[0][0]
