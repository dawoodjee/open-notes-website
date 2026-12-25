# Copyright (c) 2026, Adam Dawoodjee and Contributors
# See license.txt

"""The numbers page: does it count right, and does it forget?"""

import json
from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import getdate, set_request, today

from open_notes_website.numbers import app, app_story, count, desk, fetch, totals
from open_notes_website.numbers import story as page
from open_notes_website.www import numbers as numbers_page

PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 27_0 like Mac OS X) AppleWebKit/605.1.15 Version/27.0 Safari/604.1"
# What the app sends, whole: `Message` in the notes repo's lib/counts/diary.ts.
MESSAGE = {
	"on": "ios",
	"version": "0.5.0",
	"sync": False,
	"started": "4 weeks ago",
	"first_this_month": True,
	"back_after_a_break": False,
	"notes": "20-99",
	"last_week": {"days": "4-5", "time": "30-120 min", "used": ["search", "checklists"]},
}
LAPTOP = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/146.0 Safari/537.36"


class IntegrationTestNotesDailyTotal(IntegrationTestCase):
	def setUp(self):
		self.enterContext(patch.object(count, "key", lambda name: f"notes-numbers-test|{name}"))
		self.enterContext(patch.object(frappe.db, "commit"))
		self.forget()
		self.addCleanup(self.forget)
		for table in (totals.TABLE, "Web Page View", "Builder Page Click"):
			frappe.db.delete(table)
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")

	def forget(self):
		for found in frappe.cache.execute_command("KEYS", "notes-numbers-test|*"):
			frappe.cache.execute_command("DEL", found)

	def browse(self, ip="203.0.113.7", agent=PHONE, page="open-notes", **headers):
		"""Everything after this comes from that browser."""
		set_request(method="POST", path="/")
		headers = {"User-Agent": agent, "Referer": frappe.utils.get_url(page), **headers}
		set_request(method="POST", path="/", headers=headers)
		frappe.local.request_ip = ip
		# The limit on how fast one address may send is Frappe's own code.
		self.visit, self.click = count.visit.__wrapped__, count.click.__wrapped__

	def total(self, measure, detail=None):
		found = totals.between(measure, today(), today())
		return sum(found.values()) if detail is None else found.get(detail, 0)

	def test_people_are_counted_once_a_day_and_visits_every_time(self):
		self.browse()
		self.visit(came_from="https://www.reddit.com")
		self.visit()
		self.browse(page="apple")
		self.visit()
		self.browse(agent=LAPTOP)
		self.visit(source="Newsletter", campaign="launch")
		self.browse(ip="203.0.113.8")
		self.visit()
		count.save_waiting()

		self.assertEqual(self.total("visits"), 5)
		self.assertEqual(self.total("visitors"), 3)
		self.assertEqual(totals.between("source", today(), today()), {"Direct": 1, "newsletter": 1, "reddit.com": 1})
		self.assertEqual(self.total("campaign", "launch"), 1)
		# What Builder's own charts read.
		self.assertEqual(frappe.db.count("Web Page View"), 5)
		self.assertEqual(frappe.db.count("Web Page View", {"is_unique": 1}), 3)

	def test_a_button_pressed_twice_is_one_person_choosing_it(self):
		self.browse()
		self.click(name="Web")
		self.click(name="Web")
		self.click(name="iOS")
		self.click(name="<script>")
		count.save_waiting()
		self.assertEqual(totals.between("clicks", today(), today()), {"Web": 1, "iOS": 1})
		self.assertEqual(frappe.db.count("Builder Page Click"), 3)

	def test_who_is_not_counted(self):
		for headers in (
			{"agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
			{"agent": ""},
			{"DNT": "1"},
			{"Sec-GPC": "1"},
			{"page": "some-page-that-does-not-exist"},
			{"Referer": "https://elsewhere.example/open-notes"},
		):
			self.browse(**headers)
			self.visit()
			self.click(name="Web")
		self.browse()
		frappe.set_user("Administrator")
		self.visit()
		count.save_waiting()
		self.assertEqual(self.total("visits") + self.total("clicks"), 0)

	def test_labels_cannot_carry_a_person(self):
		self.browse()
		self.visit(
			came_from="https://mail.example/u/jo?id=42", source="jo@example.com", campaign="x" * 60, medium="a|b"
		)
		count.save_waiting()
		self.assertEqual(totals.between("source", today(), today()), {"mail.example": 1})
		self.assertEqual(self.total("campaign"), 0)
		self.assertNotIn("jo", json.dumps(frappe.get_all("Web Page View", fields=["*"]), default=str))

	def test_every_share_link_is_counted_under_its_name(self):
		for number, (_name, label) in enumerate(numbers_page.SHARE):
			self.browse(ip=f"203.0.113.{number}")
			self.visit(source=label, campaign="launch")
		self.browse(ip="203.0.113.99", agent=f"{PHONE} Telegram-Android/12.2")
		self.visit(source="telegram")
		count.save_waiting()
		found = totals.between("source", today(), today())
		self.assertEqual(found, {label: 2 if label == "telegram" else 1 for _name, label in numbers_page.SHARE})
		self.assertEqual(self.total("campaign", "launch"), len(numbers_page.SHARE))

	def test_nothing_saved_says_who_or_when(self):
		self.browse()
		self.visit()
		self.click(name="Web")
		waiting = str(frappe.cache.execute_command("LRANGE", count.key("waiting"), 0, -1))
		count.save_waiting()
		rows = frappe.get_all("Web Page View", fields=["*"]) + frappe.get_all("Builder Page Click", fields=["*"])
		saved = waiting + json.dumps(rows, default=str)
		for trace in ("203.0.113", "Safari", "iPhone", "Mozilla"):
			self.assertNotIn(trace, saved)
		for row in rows:
			for field in ("visitor_id", "browser", "browser_version", "time_zone", "user_agent"):
				self.assertFalse(row.get(field))
		self.assertEqual(len({row.creation for row in rows}), 2)  # one per table, not one per visit

	def test_what_is_kept_in_memory_ends_with_the_day(self):
		self.browse()
		self.visit()
		for name in ("salt", "seen"):
			left = frappe.cache.execute_command("TTL", count.key(f"{name}|{today()}"))
			self.assertTrue(0 < left <= 86_401, f"{name}: {left}")

	def test_a_visit_just_before_midnight_stays_on_its_day(self):
		self.browse()
		yesterday = str(getdate(today()) - timedelta(days=1))
		count.keep({"kind": "visit", "path": "/", "came_from": "", "source": "", "medium": "", "campaign": "", "first": True})
		item = json.loads(frappe.cache.execute_command("LPOP", count.key("waiting")))
		frappe.cache.execute_command("RPUSH", count.key("waiting"), json.dumps({**item, "day": yesterday}))
		count.save_waiting()
		self.assertEqual(totals.between("visitors", yesterday, yesterday), {"": 1})
		self.assertEqual(self.total("visitors"), 0)

	def test_a_failure_never_logs_who_it_was(self):
		self.browse()
		frappe.db.delete("Error Log")
		with patch.object(count, "first_today", side_effect=ValueError("203.0.113.7")):
			self.visit()
			self.click(name="Web")
		logged = json.dumps(frappe.get_all("Error Log", fields=["*"]), default=str)
		self.assertIn("ValueError", logged)
		for trace in ("203.0.113", "Safari", "iPhone"):
			self.assertNotIn(trace, logged)

	def test_a_failure_never_logs_the_secret(self):
		frappe.db.delete("Error Log")
		conf = {"notes_totals_url": "http://127.0.0.1:9/x", "notes_totals_secret": "do-not-log-me"}
		with patch.object(fetch.requests, "get", side_effect=OSError), patch.object(frappe.db, "rollback"), patch.dict(
			frappe.conf, conf
		):
			fetch.fetch_all()  # nothing listens on port 9, so this fails inside a real request
		logged = json.dumps(frappe.get_all("Error Log", fields=["*"]), default=str)
		self.assertIn("the sync server did not answer", logged)
		self.assertNotIn("do-not-log-me", logged)

	def test_the_built_in_logging_is_closed(self):
		closed = frappe.get_hooks("override_whitelisted_methods")
		for method in (
			"frappe.website.doctype.web_page_view.web_page_view.make_view_log",
			"builder.api.make_click_log",
		):
			self.assertEqual(closed[method][-1], "open_notes_website.numbers.count.ignored")

	def test_when_a_source_is_down_the_last_numbers_stay(self):
		totals.put(today(), "downloads", "Android", 12)
		totals.put(today(), "accounts", count=40)
		with patch.object(fetch.requests, "get", side_effect=OSError), patch.object(
			fetch.requests, "post", side_effect=OSError
		), patch.object(frappe.db, "rollback"), patch.object(frappe, "log_error") as logged, patch.dict(
			frappe.conf, {"notes_totals_url": "https://x.test", "notes_totals_secret": "s"}
		):
			fetch.fetch_all()
		self.assertEqual(logged.call_count, 2)
		self.assertEqual(totals.as_of("downloads", today()), {"Android": 12})
		self.assertEqual(totals.as_of("accounts", today()), {"": 40})

	def test_the_story(self):
		def ago(days):
			return getdate(today()) - timedelta(days=days)

		for day, visitors in ((ago(45), 100), (ago(5), 150)):
			totals.add(day, "visits", "/", visitors)
			totals.add(day, "visitors", count=visitors)
		totals.add(ago(61), "visits", "/", 1)
		totals.add(ago(5), "clicks", "Web", 30)
		totals.put(ago(40), "downloads", "Android", 10)
		totals.put(ago(1), "downloads", "Android", 25)
		totals.put(ago(5), "signups", count=6)
		for name, n in {"accounts": 50, "with_note": 40, "older_than_28": 20, "stayed_28": 9}.items():
			totals.put(ago(1), name, count=n)
		totals.put(ago(1), "week_joined", str(ago(20)), 8)
		totals.put(ago(1), "week_active", str(ago(20)), 4)
		totals.put(ago(1), "week_hidden", str(ago(13)), 1)

		found = frappe._dict(page.story(30))
		self.assertEqual((found.visitors, found.visitors_change), (150, "+50%"))
		self.assertEqual((found.chose, found.chose_rate), (30, 20))
		self.assertEqual(found.downloads, {"total": 15, "each": {"Android": 15}, "ever": False})
		self.assertEqual((found.signups, found.signups_rate, found.note_rate), (6, 4, 80))
		self.assertEqual([(w["joined"], w.get("rate")) for w in found.weeks], [(None, None), (8, 50)])
		self.assertIn("45%", found.fit["why"])
		self.assertEqual(page.fit({**found, "accounts": 5})["word"], "Too early to tell")
		self.assertIsNone(page.story(90)["visitors_change"])  # the period before is only half counted

	# ─── Weekly counts from the app ─────────────────────────────────────────

	def send(self, **changes):
		return app.week(**{**MESSAGE, **changes}).status_code

	def counted(self):
		app.save_waiting()
		rows = frappe.get_all(totals.TABLE, fields=["measure", "detail", "total"])
		return {(row.measure, row.detail): row.total for row in rows}

	def test_a_weekly_message_becomes_separate_totals(self):
		self.assertEqual(self.send(cmd="open_notes_website.numbers.app.week"), 204)
		self.assertEqual(self.send(on="web", first_this_month=False, last_week=None), 204)
		self.assertEqual(
			self.counted(),
			{
				("app_devices", ""): 2,
				("app_on", "ios"): 1,
				("app_on", "web"): 1,
				("app_version", "0.5.0"): 2,
				("app_sync", "no"): 2,
				("app_started", "4 weeks ago"): 2,
				("app_month", ""): 1,
				("app_notes", "20-99"): 2,
				("app_days", "4-5"): 1,
				("app_time", "30-120 min"): 1,
				("app_used", "search"): 1,
				("app_used", "checklists"): 1,
			},
		)

	def test_nothing_ties_the_parts_of_a_message_together(self):
		self.send()
		held = str(frappe.cache.execute_command("HGETALL", count.key("app waiting")))
		self.assertNotIn("20-99', 'ios", held)
		for part in frappe.cache.execute_command("HKEYS", count.key("app waiting")):
			self.assertEqual(len(json.loads(part)), 3)  # the week, what, which
		app.save_waiting()
		self.send(on="android")
		app.save_waiting()
		monday = app_story.week_of(app.today_utc())
		rows = frappe.get_all(totals.TABLE, fields=["*"])
		# A row that said when it last changed would give away which rows the
		# last message touched, and when it came.
		self.assertEqual({str(row.modified) for row in rows}, {f"{monday} 00:00:00"})
		self.assertEqual({str(row.creation) for row in rows}, {f"{monday} 00:00:00"})
		self.assertEqual({row.day for row in rows}, {monday})
		self.assertFalse(frappe.cache.execute_command("EXISTS", count.key("app waiting")))

	def test_a_strange_message_adds_nothing(self):
		for changes in (
			{"on": "jo@example.com"},
			{"on": ["ios"]},
			{"version": "0.5.0-jo"},
			{"version": "0.5.0\n"},
			{"version": 5},
			{"sync": "yes"},
			{"started": "2026-12-25"},
			{"first_this_month": 1},
			{"notes": "37"},
			{"last_week": "x"},
			{"last_week": {"days": "4", "time": "37 min", "used": []}},
			{"last_week": {**MESSAGE["last_week"], "used": "search"}},
			{"name": "Jo"},
		):
			# Taken and thrown away: refusing it would make the app send it for ever.
			self.assertEqual(self.send(**changes), 204, changes)
		self.assertEqual(app.week().status_code, 204)
		self.assertEqual(self.counted(), {})

	def test_a_feature_we_do_not_know_is_left_out(self):
		self.send(last_week={**MESSAGE["last_week"], "used": ["search", "search", "my diary", {"a": 1}]})
		self.assertEqual({k: n for k, n in self.counted().items() if k[0] == "app_used"}, {("app_used", "search"): 1})

	def test_a_flood_is_turned_away_and_the_app_tries_again_later(self):
		with patch.object(app, "MOST_A_MINUTE", 2):
			self.assertEqual([self.send() for _ in range(4)], [204, 204, 503, 503])
		self.assertEqual(self.counted()[("app_devices", "")], 2)

	def test_a_failure_never_logs_the_message(self):
		frappe.db.delete("Error Log")
		with patch.object(app, "parts", side_effect=ValueError("20-99")):
			self.assertEqual(self.send(), 503)
		logged = json.dumps(frappe.get_all("Error Log", fields=["*"]), default=str)
		self.assertIn("ValueError", logged)
		for trace in ("20-99", "30-120", "checklists", "4 weeks ago"):
			self.assertNotIn(trace, logged)

	def test_a_save_that_breaks_off_is_finished_by_the_next(self):
		self.send()
		with patch.object(app, "add", side_effect=OSError):
			self.assertRaises(OSError, app.save_waiting)
		self.send()
		app.save_waiting()  # finishes the first
		self.assertEqual(self.counted()[("app_devices", "")], 2)

	def fill_weeks(self, end):
		"""Eight full weeks: ten start each week, four of them are back a week later, two after four."""
		this = app_story.week_of(end)
		for ago in range(8, 0, -1):
			week = this - timedelta(weeks=ago)
			started = {"this week": 10}
			if ago <= 7:
				started["1 week ago"] = 4
			if ago <= 4:
				started["4 weeks ago"] = 2
			for label, n in started.items():
				totals.add(week, "app_started", label, n)
			totals.add(week, "app_devices", count=sum(started.values()))
		last = this - timedelta(weeks=1)
		totals.add(last, "app_sync", "no", 12)
		totals.add(last, "app_sync", "yes", 4)
		totals.add(last, "app_days", "2-3", 4)
		totals.add(last, "app_days", "6-7", 2)
		totals.add(last, "app_time", "over 2 hours", 2)
		totals.add(last, "app_time", "under 5 min", 4)
		totals.add(last, "app_used", "search", 5)
		totals.add(last, "app_month", count=16)
		totals.add(this, "app_devices", count=3)
		return this

	def test_the_story_of_everyone_who_shares_counts(self):
		end = getdate("2027-03-17")  # a Wednesday
		self.fill_weeks(end)
		found = frappe._dict(app_story.everyone(end))
		self.assertEqual((found.devices, found.devices_change, found.so_far, found.new), (16, "same as before", 3, 10))
		self.assertEqual((found.month, found.month_name), (16, "March 2027"))
		self.assertEqual(found.per_day, 3)  # (4 × 2.5 + 2 × 6.5) ÷ 7
		self.assertEqual((found.signed_out, found.signed_out_rate), (12, 75))
		self.assertEqual([b["name"] for b in found.time], ["under 5 min", "over 2 hours"])  # in order, not by size
		stays = {s["weeks"]: (s["started"], s["returned"], s["rate"]) for s in found.stays if s["rate"] is not None}
		self.assertEqual(stays, {1: (70, 28, 40), 4: (40, 8, 20)})
		self.assertEqual([s["weeks"] for s in found.stays if s["known_on"]], [8, 12])

	def test_a_group_under_five_stays_hidden(self):
		end = getdate("2027-03-17")
		last = app_story.week_of(end) - timedelta(weeks=1)
		totals.add(last - timedelta(weeks=1), "app_devices", count=4)
		totals.add(last - timedelta(weeks=1), "app_started", "this week", 4)
		totals.add(last, "app_devices", count=4)
		totals.add(last, "app_started", "1 week ago", 3)
		for measure, detail in (("app_time", "over 2 hours"), ("app_used", "lock"), ("app_notes", "100+"), ("app_sync", "no")):
			totals.add(last, measure, detail, 4)
		found = frappe._dict(app_story.everyone(end))
		self.assertEqual((found.devices, found.small), (4, True))
		for hidden in (found.time, found.used, found.notes, found.versions, found.on, found.signed_out, found.per_day):
			self.assertIsNone(hidden)
		self.assertEqual([(s["rate"], s["returned"]) for s in found.stays], [(None, None)] * 4)

	def test_before_the_first_full_week(self):
		end = getdate("2027-03-17")
		self.assertIsNone(app_story.everyone(end)["since"])
		totals.add(app_story.week_of(end), "app_devices", count=2)
		found = frappe._dict(app_story.everyone(end))
		self.assertEqual((found.so_far, found.devices), (2, None))
		self.assertEqual(str(found.first_full_week), "21 March")

	def test_desk_and_the_page_agree_about_the_app(self):
		self.fill_weeks(getdate(today()))
		frappe.set_user("Administrator")
		found = page.story(30)["app"]
		card = lambda name: desk.card({"show": name})
		self.assertEqual((card("app_devices"), card("app_stay_4")), (str(found["devices"]), "20%"))
		self.assertEqual(card("app_signed_out"), "12 (75%)")
		self.assertEqual(card("app_stay_12"), "–")
		self.assertEqual(desk.ranked("app_time"), [("under 5 min", 4), ("over 2 hours", 2)])
		self.assertEqual(desk.chart({"show": "app_weeks"})["datasets"][0]["values"][-1], 16)

	def test_the_page_is_private(self):
		self.assertRaises(frappe.Redirect, numbers_page.get_context, frappe._dict())
		frappe.set_user("test@example.com")
		self.assertRaises(frappe.PermissionError, numbers_page.get_context, frappe._dict())

	def test_desk_says_the_same_as_the_page(self):
		for name, n in {"accounts": 40, "with_note": 30, "active_7": 12, "older_than_28": 20, "stayed_28": 9}.items():
			totals.put(today(), name, count=n)
		totals.put(today(), "signups", count=6)
		totals.put(today(), "downloads", "Android", 25)
		totals.add(today(), "visits", "/", 80)
		totals.add(today(), "visitors", count=50)
		totals.add(today(), "clicks", "Web", 10)
		totals.add(today(), "clicks", "Source Code", 2)
		frappe.set_user("Administrator")
		found = page.story(30)

		def card(name):
			return desk.card({"show": name})

		self.assertEqual((card("visitors"), card("chose"), card("with_note")), ("50", "10 (20%)", "30 (75%)"))
		self.assertEqual((card("active_7"), card("stayed_28"), card("downloads")), ("12", "9 of 20", "25"))
		self.assertEqual(card("quiet"), "–")  # never answered is not zero
		self.assertEqual(desk.summary()["fit"], found["fit"])
		steps = [("Visitors", 50), ("Chose Web, Android or iOS", 10), ("Downloads, ever", 25), ("Signed up", 6)]
		self.assertEqual(desk.ranked("path"), steps)
		self.assertEqual(desk.ranked("buttons"), [("Web", 10), ("Source Code", 2)])

	def test_a_day_without_an_answer_keeps_the_last_number(self):
		for days_ago, n in ((40, 7), (4, 9), (1, 11)):
			totals.put(getdate(today()) - timedelta(days=days_ago), "active_7", count=n)
		frappe.set_user("Administrator")
		drawn = desk.chart({"show": "active", "days": "7"})
		week = next(d["values"] for d in drawn["datasets"] if d["name"] == "Last 7 days")
		self.assertEqual(week, [7, 7, 9, 9, 9, 11, 11])

	def test_every_chart_and_card_draws_with_nothing_counted(self):
		frappe.set_user("Administrator")
		for name in desk.CHARTS:
			self.assertIsInstance(desk.chart({"show": name}), dict)
		for name in ("path", "sources", "campaigns", "buttons"):
			self.assertIsInstance(desk.ranked(name), list)
		for name in desk.FIGURES:
			self.assertIsInstance(desk.card({"show": name}), str)

	def test_desk_is_private(self):
		from open_notes_website.open_notes_website.dashboard_chart_source.notes_numbers import notes_numbers

		for user in ("Guest", "test@example.com"):
			frappe.set_user(user)
			for ask in (
				desk.summary,
				lambda: desk.card({"show": "visitors"}),
				lambda: desk.ranked("sources"),
				lambda: notes_numbers.get({"show": "visitors"}),
			):
				self.assertRaises(frappe.PermissionError, ask)

	def test_insights_says_the_same_as_the_page(self):
		if "insights" not in frappe.get_installed_apps():
			self.skipTest("Insights isn't on this site")
		from insights.api.view import get_chart_data

		from open_notes_website.numbers.story import story

		# Insights reads through its own connection, so it only sees what is saved.
		frappe.db.rollback()
		frappe.set_user("Administrator")
		dashboard = frappe.get_doc("Insights Dashboard v3", "notes-working")
		when = next(item for item in frappe.parse_json(dashboard.items) if item["type"] == "filter")
		chosen = {"When": {"operator": when["default_operator"], "value": when["default_value"]}}
		rows = get_chart_data("notes-path", "notes-working", chosen, force=True)["rows"]
		page = story(30)
		found = {row["step"]: row["People"] for row in rows}
		for step, name in (("1. Visited", "visitors"), ("2. Chose a version", "chose"), ("3. Signed up", "signups")):
			self.assertEqual(found.get(step, 0), page[name])

		app = page["app"]
		shown = lambda chart: get_chart_data(chart, "notes-working", {}, force=True)["rows"]
		self.assertEqual([row["Devices"] for row in shown("notes-app-weeks")], [w["devices"] for w in app.get("weeks", [])])
		self.assertEqual(
			{int(row["after"][:2]): round(row["Out of 100"]) for row in shown("notes-app-back")},
			{stay["weeks"]: stay["rate"] for stay in app.get("stays", []) if stay["rate"] is not None},
		)

		for user in ("Guest", "test@example.com"):
			frappe.set_user(user)
			self.assertRaises(frappe.PermissionError, get_chart_data, "notes-path", "notes-working")
