import frappe


def execute():
	"""Builder's own charts are no longer fed: the audience app shows more, without them."""
	frappe.db.set_single_value("Website Settings", "enable_view_tracking", 0)
