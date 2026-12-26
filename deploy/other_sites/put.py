"""Puts a privacy page on the other sites of this bench, until each site's own app has it.
Safe to run again. It only touches the page at /privacy.

From the bench's sites folder:
    ../env/bin/python ../apps/open_notes_website/deploy/other_sites/put.py <site> [--undo]
A privacy page someone edited in Builder is left alone.
"""

import hashlib
import json
import sys
from pathlib import Path

import frappe

SITES = {"adam.dawoodjee.com": "adam.html", "mii.bantoo.app": "mii.html"}
HERE = Path(__file__).parent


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
	seen = Path(frappe.get_site_path("private", "privacy_page.sha"))
	name = frappe.db.get_value("Builder Page", {"route": "privacy"})
	page = frappe.get_doc("Builder Page", name) if name else frappe.new_doc("Builder Page")
	if name and not (seen.exists() and seen.read_text() == digest(page.blocks)):
		return print("the privacy page was edited in Builder, or isn't ours: left alone")
	blocks = [block([block(html=(HERE / SITES[site]).read_text())], body=True)]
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
