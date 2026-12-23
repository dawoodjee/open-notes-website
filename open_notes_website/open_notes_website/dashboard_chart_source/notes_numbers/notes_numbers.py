import frappe

from open_notes_website.numbers.desk import chart


# Not cached: the sums are small, and an old answer would disagree with /numbers.
@frappe.whitelist()
def get(filters: str | dict | None = None):
	return chart(filters)
