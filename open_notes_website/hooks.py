app_name = "open_notes_website"
app_title = "Open Notes Website"
app_publisher = "Adam Dawoodjee"
app_description = "Marketing site for Notes, a local-first end-to-end encrypted notes app"
app_email = "adam.dawoodjee@gmail.com"
app_license = "mit"

# Apps
# ------------------

# Builder renders the page (builder_files/ is imported by its after_app_install).
required_apps = ["builder"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "open_notes_website",
# 		"logo": "/assets/open_notes_website/logo.png",
# 		"title": "Open Notes Website",
# 		"route": "/open_notes_website",
# 		"has_permission": "open_notes_website.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/open_notes_website/css/open_notes_website.css"
# app_include_js = "/assets/open_notes_website/js/open_notes_website.js"

# include js, css files in header of web template
# web_include_css = "/assets/open_notes_website/css/open_notes_website.css"
# web_include_js = "/assets/open_notes_website/js/open_notes_website.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "open_notes_website/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "open_notes_website/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "open_notes_website.utils.jinja_methods",
# 	"filters": "open_notes_website.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "open_notes_website.install.before_install"
# after_install = "open_notes_website.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "open_notes_website.uninstall.before_uninstall"
# after_uninstall = "open_notes_website.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "open_notes_website.utils.before_app_install"
# after_app_install = "open_notes_website.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "open_notes_website.utils.before_app_uninstall"
# after_app_uninstall = "open_notes_website.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "open_notes_website.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "open_notes_website.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["open_notes_website.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"open_notes_website.tasks.all"
# 	],
# 	"daily": [
# 		"open_notes_website.tasks.daily"
# 	],
# 	"hourly": [
# 		"open_notes_website.tasks.hourly"
# 	],
# 	"weekly": [
# 		"open_notes_website.tasks.weekly"
# 	],
# 	"monthly": [
# 		"open_notes_website.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "open_notes_website.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "open_notes_website.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "open_notes_website.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "open_notes_website.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["open_notes_website.utils.before_request"]
# after_request = ["open_notes_website.utils.after_request"]

# Job Events
# ----------
# before_job = ["open_notes_website.utils.before_job"]
# after_job = ["open_notes_website.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"open_notes_website.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


# ─── The numbers page (/numbers) ───────────────────────────────────────────
# Counting without watching anyone: open_notes_website/numbers/count.py.

# Builder shows its charts only while Website Settings' tracking switch is on.
# That switch also puts a browser-fingerprinting script on every page. This says
# "off" to every page, whatever the switch says. The two addresses that script
# reports to don't look at website_context, so they are closed separately.
# Builder's charts are then fed by our counter and nothing else.
website_context = {"enable_view_tracking": 0}

override_whitelisted_methods = {
	"frappe.website.doctype.web_page_view.web_page_view.make_view_log": "open_notes_website.numbers.count.ignored",
	"builder.api.make_click_log": "open_notes_website.numbers.count.ignored",
}

after_install = "open_notes_website.numbers.setup.turn_on_builder_charts"

scheduler_events = {
	"hourly": [
		"open_notes_website.numbers.count.save_waiting",
		"open_notes_website.numbers.app.save_waiting",
	],
	"cron": {"15 */6 * * *": ["open_notes_website.numbers.fetch.fetch_all"]},
}

# The two text blocks on Desk's "Notes Numbers" page. Frappe imports the page,
# its cards and its charts from files by itself, but not this kind.
importable_doctypes = ["custom_html_block"]
