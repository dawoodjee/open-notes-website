"""Weekly counts from the app, from people who said yes.

A device sends one short summary a week (`Message` in the notes repo's
lib/counts/diary.ts). There is no ID in it, and nobody's address reaches this
file: the web server's `location = /count` takes it off first
(deploy/nginx/web-app.conf).

The same test as in count.py: if someone forced us to hand over everything we
hold, would it say anything about one person? So a message is taken apart as it
arrives. Its parts become separate totals, "iOS: 12" and "search: 7", and
nothing anywhere says the person on iOS was the one who searched:

- In memory, each part is its own counter. The message itself is not kept.
- Once an hour the counters move to `Notes Daily Total`, under that week's
  Monday. Rows carry the Monday as their time too. A real time would show which
  rows changed together, and so what the last message said.

What the app may say is listed here, word for word. Anything else is dropped,
so a changed app can't quietly start sending more.
"""

import json
import re
from datetime import date, datetime, timezone

import frappe
from werkzeug.wrappers import Response

from open_notes_website.numbers import count
from open_notes_website.numbers.app_story import week_of
from open_notes_website.numbers.totals import add

ON = ("ios", "android", "web")
STARTED = ("this week", "1 week ago", "4 weeks ago", "8 weeks ago", "12 weeks ago", "another week", "joined later")
NOTES = ("0", "1-4", "5-19", "20-99", "100+")
DAYS = ("1", "2-3", "4-5", "6-7")
TIME = ("under 5 min", "5-30 min", "30-120 min", "over 2 hours")
FEATURES = ("search", "find", "folders", "pins", "checklists", "lists", "headings", "colours", "lock", "files")
VERSION = re.compile(r"\d{1,2}\.\d{1,3}\.\d{1,3}")
FIELDS = {"on", "version", "sync", "started", "first_this_month", "back_after_a_break", "notes", "last_week"}

# The web server limits each address. This limits everyone together, so a flood
# from many addresses can't fill the memory or the table.
MOST_A_MINUTE = 300

TAKEN, TRY_LATER = 204, 503


@frappe.whitelist(allow_guest=True, methods=["POST"])
def week(**message):
	"""204 means done with it: the app won't send it again. That is also the
	answer to a message that makes no sense, which would never make more."""
	message.pop("cmd", None)
	try:
		if too_many():
			return Response(status=TRY_LATER)
		keep(parts(message))
		return Response(status=TAKEN)
	except Exception as error:
		kind = type(error).__name__
	# Outside the `except`, and by kind alone: Frappe's error log saves every
	# value in play, and here that is the message.
	message.clear()
	frappe.log_error("Numbers: a weekly count could not be added", kind)
	return Response(status=TRY_LATER)


def parts(message: dict) -> list[tuple[str, str]]:
	"""The separate things a message adds one to. None at all if any of it is strange."""
	last = message.get("last_week")
	yes_or_no = [message.get(name) for name in ("sync", "first_this_month", "back_after_a_break")]
	version = message.get("version")
	fine = (
		set(message) == FIELDS
		and message["on"] in ON
		and isinstance(version, str)
		and VERSION.fullmatch(version)
		and all(isinstance(answer, bool) for answer in yes_or_no)
		and message["started"] in STARTED
		and message["notes"] in NOTES
		and (last is None or fine_week(last))
	)
	if not fine:
		return []
	found = [
		("app_devices", ""),
		("app_on", message["on"]),
		("app_version", version),
		("app_sync", "yes" if message["sync"] else "no"),
		("app_started", message["started"]),
		("app_notes", message["notes"]),
	]
	if message["first_this_month"]:
		found.append(("app_month", ""))
	if message["back_after_a_break"]:
		found.append(("app_back", ""))
	if last:
		found += [("app_days", last["days"]), ("app_time", last["time"])]
		# A newer app may know a feature we don't yet: only that word is dropped.
		found += [("app_used", feature) for feature in FEATURES if feature in last["used"]]
	return found


def fine_week(last) -> bool:
	return (
		isinstance(last, dict)
		and set(last) == {"days", "time", "used"}
		and last["days"] in DAYS
		and last["time"] in TIME
		and isinstance(last["used"], list)
	)


def today_utc() -> date:
	"""The app's weeks are in UTC, so they don't hint at where someone lives."""
	return datetime.now(timezone.utc).date()


# ─── In memory, for up to an hour ──────────────────────────────────────────


def too_many() -> bool:
	minute = count.key(f"app minute|{datetime.now(timezone.utc):%H:%M}")
	so_far = frappe.cache.execute_command("INCR", minute)
	frappe.cache.execute_command("EXPIRE", minute, 120)
	return so_far > MOST_A_MINUTE


def keep(found: list[tuple[str, str]]):
	monday = str(week_of(today_utc()))
	for measure, detail in found:
		frappe.cache.execute_command("HINCRBY", count.key("app waiting"), json.dumps([monday, measure, detail]), 1)


# ─── Once an hour: from memory to totals ───────────────────────────────────


def save_waiting():
	save_moved()  # what a save that broke off left behind
	if frappe.cache.execute_command("EXISTS", count.key("app waiting")):
		# Moved aside first, so what arrives meanwhile starts a new pile.
		frappe.cache.execute_command("RENAME", count.key("app waiting"), count.key("app saving"))
		save_moved()


def save_moved():
	redis, saving = frappe.cache, count.key("app saving")
	for part in redis.execute_command("HKEYS", saving):
		monday, measure, detail = json.loads(part)
		add(monday, measure, detail, int(redis.execute_command("HGET", saving, part)), at=monday)
	frappe.db.commit()  # nosemgrep: it must be saved before it leaves memory
	redis.execute_command("DEL", saving)
