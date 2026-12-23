import frappe


def turn_on_builder_charts():
	"""Builder shows its charts only while this switch is on. Its fingerprinting
	script stays off: see `website_context` in hooks.py."""
	frappe.db.set_single_value("Website Settings", "enable_view_tracking", 1)
