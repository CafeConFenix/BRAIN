"""
Proactive suggestions BRAIN works out on its own from how the household
actually uses it, instead of something the user had to teach it explicitly
(that is what the memory module is for).

For now this looks only at the shopping history: products bought repeatedly
at a roughly steady pace. If one of them looks "due" again by its own usual
pace, and it is not already on the shopping list or in the pantry, BRAIN
suggests adding it. No new data is collected for this; it only reads what
the shopping module already records every time something is marked bought.

This is read-only and has no state of its own, so it needs no locking.
"""

from datetime import date
from statistics import mean
from typing import List, Optional

from brain.i18n import t
from brain.modules.inventory import normalize

MIN_OCCURRENCES = 3  # need at least this many past purchases to trust a pace
MIN_AVERAGE_DAYS = 2  # ignore products bought more than once the same day/very often
DUE_RATIO = 0.85  # suggest once this fraction of the usual gap has already passed
MAX_SUGGESTIONS = 5


class Insights:
    def recurring_shopping(self, today: Optional[date] = None) -> List[dict]:
        """
        Products that are probably running out again, guessed from the pace
        of past purchases. Each item has the product name, its usual gap in
        days and how many days have passed since it was last bought.
        """

        from brain.modules.shopping import Shopping
        from brain.modules.inventory import Inventory

        today = today or date.today()
        shopping = Shopping()

        by_product = {}

        for record in shopping.history(limit=100_000):
            try:
                day = date.fromisoformat(str(record.get("date", "")))
            except ValueError:
                continue

            key = normalize(record.get("product", ""))

            if not key:
                continue

            entry = by_product.setdefault(key, {"name": record["product"], "dates": []})
            entry["dates"].append(day)

        current_list = {normalize(i.get("product", "")) for i in shopping.items()}

        try:
            pantry_keys = {normalize(p.get("name", "")) for p in Inventory().everything()}
        except Exception:
            pantry_keys = set()

        suggestions = []

        for key, entry in by_product.items():
            if key in current_list or key in pantry_keys:
                continue

            dates = sorted(set(entry["dates"]))

            if len(dates) < MIN_OCCURRENCES:
                continue

            intervals = [(b - a).days for a, b in zip(dates, dates[1:]) if (b - a).days > 0]

            if not intervals:
                continue

            average = mean(intervals)

            if average < MIN_AVERAGE_DAYS:
                continue

            since_last = (today - dates[-1]).days

            if since_last >= average * DUE_RATIO:
                suggestions.append(
                    {
                        "product": entry["name"],
                        "usual_days": round(average),
                        "days_since": since_last,
                    }
                )

        suggestions.sort(key=lambda s: s["days_since"] - s["usual_days"], reverse=True)

        return suggestions[:MAX_SUGGESTIONS]

    def suggestions_text(self, today: Optional[date] = None) -> List[str]:
        """The same suggestions, worded as ready-to-show sentences."""

        return [
            t(
                "You usually buy {0} about every {1} days; it has been {2}. Want me to add it to the shopping list?",
                item["product"],
                item["usual_days"],
                item["days_since"],
            )
            for item in self.recurring_shopping(today)
        ]
