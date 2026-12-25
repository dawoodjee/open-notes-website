# The audience app is what counts and loads Google Analytics and Clarity. Without it there is nothing to choose.
data.analytics_on = bool(frappe.db.exists("DocType", "Audience Settings"))
# Visibility conditions only test truthiness, so "no analytics" needs its own key.
data.analytics_off = not data.analytics_on
