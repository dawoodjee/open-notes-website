# The "change your choice" button only means something when analytics are set up.
data.analytics_on = bool(
	frappe.db.get_single_value("Open Notes Website Settings", "ga_measurement_id")
	or frappe.db.get_single_value("Open Notes Website Settings", "clarity_project_id")
)
# Visibility conditions only test truthiness, so "no analytics" needs its own key.
data.analytics_off = not data.analytics_on