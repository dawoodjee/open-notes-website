import frappe

from open_notes_website.numbers.story import GAPS, RANGES, in_range, story

no_cache = 1
sitemap = 0

# Where a link gets shared: the name on the button, and the label in the link.
SHARE = (
	("WhatsApp", "whatsapp"),
	("Reddit", "reddit"),
	("X", "x"),
	("LinkedIn", "linkedin"),
	("Instagram", "instagram"),
	("Facebook", "facebook"),
	("TikTok", "tiktok"),
	("YouTube", "youtube"),
	("Telegram", "telegram"),
	("Email", "email"),
	("Hacker News", "hacker-news"),
	("Product Hunt", "product-hunt"),
)


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/numbers"
		# Not the default 301: a browser remembers those, even after signing in.
		raise frappe.Redirect(302)
	frappe.only_for("System Manager")

	context.days = in_range(frappe.form_dict.get("days"))
	context.ranges, context.share, context.gaps = RANGES, SHARE, GAPS
	context.update(story(context.days))
	return context
