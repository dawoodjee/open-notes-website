"""Small sums that both stories share."""

from frappe import _


def rate(part, whole) -> int | None:
	return round(100 * part / whole) if part is not None and whole else None


def change(now, then) -> str | None:
	if not then:
		return None
	percent = round(100 * (now - then) / then)
	return _("same as before") if percent == 0 else f"{'+' if percent > 0 else '−'}{abs(percent)}%"


def bars(found: dict[str, int], most=6) -> list[dict]:
	top = max(found.values(), default=0)
	return [{"name": n, "count": c, "width": max(2, round(100 * c / top))} for n, c in list(found.items())[:most]]
