import unittest
from datetime import date, timedelta

from tests.helpers import CaseBrain


class TestInsights(CaseBrain):
    def module(self, name):
        return self.brain.modules.get(name)

    def _buy(self, shopping, product, days_ago):
        shopping.data.read_module("shopping")  # ensures the file exists
        record = {"product": product, "quantity": 1, "date": (date.today() - timedelta(days=days_ago)).isoformat()}
        shopping.add_record("history", record)

    def test_no_suggestion_with_too_little_history(self):
        shopping = self.module("shopping")
        insights = self.module("insights")

        self._buy(shopping, "Leche", 10)
        self._buy(shopping, "Leche", 5)

        self.assertEqual(insights.recurring_shopping(), [])

    def test_suggests_a_product_overdue_by_its_own_pace(self):
        shopping = self.module("shopping")
        insights = self.module("insights")

        for days_ago in (20, 15, 10, 6):
            self._buy(shopping, "Leche", days_ago)

        suggestions = insights.recurring_shopping()

        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]["product"], "Leche")
        self.assertEqual(suggestions[0]["usual_days"], 5)

        texts = insights.suggestions_text()
        self.assertIn("Leche", texts[0])

    def test_no_suggestion_if_already_on_the_shopping_list(self):
        shopping = self.module("shopping")
        insights = self.module("insights")

        for days_ago in (20, 15, 10, 6):
            self._buy(shopping, "Leche", days_ago)

        shopping.add("Leche")

        self.assertEqual(insights.recurring_shopping(), [])

    def test_no_suggestion_if_already_in_the_pantry(self):
        shopping = self.module("shopping")
        inventory = self.module("inventory")
        insights = self.module("insights")

        for days_ago in (20, 15, 10, 6):
            self._buy(shopping, "Leche", days_ago)

        inventory.add("Leche", 1, "fridge")

        self.assertEqual(insights.recurring_shopping(), [])

    def test_no_suggestion_if_not_actually_overdue(self):
        shopping = self.module("shopping")
        insights = self.module("insights")

        # Bought every 10 days, but the last purchase was only yesterday.
        for days_ago in (31, 21, 11, 1):
            self._buy(shopping, "Leche", days_ago)

        self.assertEqual(insights.recurring_shopping(), [])


if __name__ == "__main__":
    unittest.main()
