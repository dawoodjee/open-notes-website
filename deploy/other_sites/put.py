"""Puts the analytics tag (public/js/analytics.js) and a privacy page on the other sites of this bench.
Safe to run again. It only touches its own tag and the page at /privacy.

From the bench's sites folder:
    ../env/bin/python ../apps/open_notes_website/deploy/other_sites/put.py <site> [--undo]
A privacy page someone edited in Builder is left alone.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import frappe

SITES = {
	"adam.dawoodjee.com": {
		"page": "adam.html",
		"quiet": "/games/rager/play",
		"projects": [
			["/mii"],
			["/games/rager/play", "G-8W030ELCEN", ""],
			["/games/rager", "G-8W030ELCEN", "zyp1qon470"],
			["/", "G-XGFXQBC5LT", "zyp2ny2zy4"],
		],
	},
	# The till is /pos. It shows shops' customers and sales, so nothing may ever load there.
	"mii.bantoo.app": {"page": "mii.html", "quiet": "", "projects": [["/pos"], ["/", "G-K9LSXP0KLL", "zyp0pdpio9"]]},
}
TAG = re.compile(r'\n?<script defer src="/assets/open_notes_website/js/analytics\.js[^>]*></script>')
HERE = Path(__file__).parent


def tag(setup: dict) -> str:
	script = (HERE / "../../open_notes_website/public/js/analytics.js").read_bytes()
	quiet = f' data-quiet="{setup["quiet"]}"' if setup["quiet"] else ""
	return (
		f'\n<script defer src="/assets/open_notes_website/js/analytics.js?v={hashlib.sha256(script).hexdigest()[:8]}"'
		f" data-projects='{json.dumps(setup['projects'])}' data-privacy=\"/privacy\"{quiet}></script>"
	)


def digest(blocks) -> str:
	return hashlib.sha256((blocks or "").encode()).hexdigest()


def block(children=None, html=None, body=False) -> dict:
	made = {
		"blockId": "privacy-body" if body else "privacy-text", "element": "div", "children": children or [],
		"baseStyles": {}, "mobileStyles": {}, "tabletStyles": {}, "rawStyles": {}, "attributes": {}, "customAttributes": {}, "classes": [],
	}  # fmt: skip
	if body:
		made |= {"blockName": "body", "originalElement": "body"}
	if html:
		made["innerHTML"] = html
	return made


def put(site: str, undo: bool):
	setup = SITES[site]
	settings = frappe.get_doc("Builder Settings")
	settings.head_html = TAG.sub("", settings.head_html or "") + ("" if undo else tag(setup))
	settings.save()

	seen = Path(frappe.get_site_path("private", "privacy_page.sha"))
	name = frappe.db.get_value("Builder Page", {"route": "privacy"})
	page = frappe.get_doc("Builder Page", name) if name else frappe.new_doc("Builder Page")
	if name and not (seen.exists() and seen.read_text() == digest(page.blocks)):
		return print("the privacy page was edited in Builder, or isn't ours: left alone")
	blocks = [block([block(html=(HERE / setup["page"]).read_text())], body=True)]
	page.update({"page_title": "Privacy", "route": "privacy", "published": int(not undo), "blocks": json.dumps(blocks), "draft_blocks": None})
	page.save()
	page.reload()
	seen.write_text(digest(page.blocks))


if __name__ == "__main__":
	frappe.init(sys.argv[1], sites_path=".")
	frappe.connect()
	frappe.set_user("Administrator")
	put(sys.argv[1], "--undo" in sys.argv)
	frappe.db.commit()
	frappe.clear_cache()
	print("done:", sys.argv[1])
