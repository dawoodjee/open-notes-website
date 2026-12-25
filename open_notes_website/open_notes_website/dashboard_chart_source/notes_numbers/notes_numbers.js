frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Notes Numbers"] = {
	method: "open_notes_website.open_notes_website.dashboard_chart_source.notes_numbers.notes_numbers.get",
	filters: [
		{
			fieldname: "show",
			label: __("Chart"),
			fieldtype: "Select",
			options: ["visitors", "active", "weeks", "app_weeks"],
			reqd: 1,
			hidden: 1,
		},
		{
			fieldname: "days",
			label: __("Days"),
			fieldtype: "Select",
			options: ["7", "30", "90"],
			default: "30",
			reqd: 1,
		},
	],
};
