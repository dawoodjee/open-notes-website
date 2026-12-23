"""Counting visits and clicks without knowing whose they are.

The test for anything added here: if someone forced us to hand over everything
this file ever stored, would it say anything about one person? It must not.

How a visitor is counted once a day, and then forgotten:

- The server mixes the visitor's address and browser name with a random value
  (the "salt") into a scrambled code, and asks: seen today already?
- The salt and the codes live only in Redis, which for this site keeps nothing
  on disk, and both expire at the end of the day. Without the salt the code
  can't be worked out again, even by us.
- What gets saved is "one more visitor", in hourly batches, so a row doesn't
  even say when somebody came by.

Rows go into the two tables Builder's own charts read, so those charts work
without Builder's script, which would recognise people by fingerprinting their
browser. hooks.py keeps that script off every page and closes the two addresses
it reports to.
"""

import functools
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta
from urllib.parse import urlparse

import frappe
from frappe.rate_limiter import rate_limit
from frappe.utils import get_datetime, now_datetime
from frappe.utils.caching import redis_cache

from open_notes_website.numbers.totals import add

# The only clicks counted: the page's script can't name anything else.
CLICKS = ("Web", "Android", "iOS", "Copy install line", "Source Code", "Contribute", "Reach out", "Version")

# No chat apps here: their link previews never run the page's script, while people
# who tap a link inside Telegram do, in a browser that has "Telegram" in its name.
BOTS = re.compile(
	r"bot|crawl|spider|slurp|preview|headless|lighthouse|pagespeed|monitor|uptime|scan|fetch|curl|wget|python|"
	r"go-http|java/|okhttp|axios|node|facebookexternalhit|embed",
	re.I,
)

# Labels come from links anyone can write, so only plain words get through. No
# "@" and no long strings: a label must not be able to carry somebody's email.
LABEL = re.compile(r"^[\w .\-]{1,40}$")
HOST = re.compile(r"^[a-z0-9.\-]{1,100}$")

# A flood can't fill the memory: past this, visits are simply not counted.
MAX_WAITING = 20_000


# ─── What the page's script calls ──────────────────────────────────────────


def forgetful(count):
	"""Frappe's error log saves every value in play, and here that includes the
	visitor's address and browser. So a failure is logged by its kind alone."""

	@functools.wraps(count)
	def quietly(*args, **kwargs):
		try:
			return count(*args, **kwargs)
		except Exception as error:
			kind = type(error).__name__
		frappe.log_error("Numbers: a visit could not be counted", kind)

	return quietly


@frappe.whitelist(allow_guest=True, methods=["POST"])
def ignored(**kwargs):
	"""Stands in for the addresses Builder's fingerprinting script reports to."""


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60)
@forgetful
def visit(
	came_from: str | None = None,
	source: str | None = None,
	medium: str | None = None,
	campaign: str | None = None,
):
	path = countable_page()
	if path is None:
		return
	keep(
		{
			"kind": "visit",
			"path": path,
			"came_from": site_name(came_from),
			"source": label(source),
			"medium": label(medium),
			"campaign": label(campaign),
			"first": first_today("visit"),
		}
	)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60)
@forgetful
def click(name: str | None = None):
	path = countable_page()
	if path is None or name not in CLICKS:
		return
	keep({"kind": "click", "path": path, "name": name, "first": first_today(f"click {name}")})


# ─── Deciding what counts ──────────────────────────────────────────────────


def countable_page() -> str | None:
	"""The page this came from, or None when it shouldn't be counted."""
	headers = frappe.request.headers
	if frappe.session.user != "Guest":
		return None
	if headers.get("DNT") == "1" or headers.get("Sec-GPC") == "1":
		return None
	agent = headers.get("User-Agent") or ""
	if not agent or BOTS.search(agent):
		return None
	page = headers.get("Referer")
	if not page or not frappe.utils.is_site_link(page):
		return None
	path = urlparse(page).path.strip("/") or "/"
	return path if path in pages() else None


@redis_cache(ttl=300)
def pages() -> list[str]:
	return ["/", *frappe.get_all("Builder Page", {"published": 1}, pluck="route")]


def label(text: str | None) -> str:
	text = (text or "").strip().lower()
	return text if LABEL.match(text) else ""


def site_name(url: str | None) -> str:
	"""Only the name of the site, never the page on it."""
	host = (urlparse(url or "").hostname or "").removeprefix("www.")
	own = (urlparse(frappe.utils.get_url()).hostname or "").removeprefix("www.")
	return host if HOST.match(host) and host != own else ""


# ─── Memory only ───────────────────────────────────────────────────────────

# Raw Redis keys, not frappe.cache's own: clearing the site's cache on a deploy
# must not drop the last hour or count everyone twice.


def key(name: str) -> str:
	return f"notes-numbers|{frappe.local.site}|{name}"


def first_today(what: str) -> bool:
	redis = frappe.cache
	now = now_datetime()
	day = now.strftime("%Y-%m-%d")
	left = int((datetime(now.year, now.month, now.day) + timedelta(days=1) - now).total_seconds()) + 1

	redis.execute_command("SET", key(f"salt|{day}"), secrets.token_hex(32), "NX", "EX", left)
	salt = redis.execute_command("GET", key(f"salt|{day}"))
	if not salt:
		return False
	who = f"{frappe.local.request_ip}|{frappe.request.headers.get('User-Agent')}|{what}"
	code = hmac.new(salt, who.encode(), hashlib.sha256).hexdigest()[:20]
	new = redis.execute_command("SADD", key(f"seen|{day}"), code)
	redis.execute_command("EXPIRE", key(f"seen|{day}"), left)
	return bool(new)


def keep(item: dict):
	if frappe.cache.execute_command("LLEN", key("waiting")) >= MAX_WAITING:
		return
	item["day"] = now_datetime().strftime("%Y-%m-%d")
	frappe.cache.execute_command("RPUSH", key("waiting"), json.dumps(item))


# ─── Once an hour: from memory to totals ───────────────────────────────────


def save_waiting():
	redis = frappe.cache
	count = redis.execute_command("LLEN", key("waiting"))
	if not count:
		return
	items = [json.loads(i) for i in redis.execute_command("LRANGE", key("waiting"), 0, count - 1)]

	today = now_datetime().strftime("%Y-%m-%d")
	views, clicks = [], []
	for item in items:
		# Every row of a batch carries the batch's time, not the visit's. A visit
		# from just before midnight still belongs to its own day.
		when = now_datetime() if item["day"] == today else get_datetime(f"{item['day']} 23:59:59")
		base = [frappe.generate_hash(length=10), when, when, "Guest", "Guest", item["path"], int(item["first"])]
		if item["kind"] == "visit":
			came_from = f"https://{item['came_from']}" if item["came_from"] else ""
			views.append([*base, came_from, item["source"], item["medium"], item["campaign"]])
			add(item["day"], "visits", item["path"])
			if item["first"]:
				add(item["day"], "visitors")
				add(item["day"], "source", item["source"] or item["came_from"] or "Direct")
				if item["campaign"]:
					add(item["day"], "campaign", item["campaign"])
		else:
			clicks.append([*base, item["name"], item["name"]])
			if item["first"]:
				add(item["day"], "clicks", item["name"])

	common = ["name", "creation", "modified", "owner", "modified_by", "path", "is_unique"]
	if views:
		frappe.db.bulk_insert("Web Page View", [*common, "referrer", "source", "medium", "campaign"], views)
	if clicks:
		frappe.db.bulk_insert("Builder Page Click", [*common, "element", "text"], clicks)
	frappe.db.commit()  # nosemgrep: the batch must be saved before it leaves memory
	redis.execute_command("LTRIM", key("waiting"), count, -1)
