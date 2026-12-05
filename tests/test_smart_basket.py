"""Unit tests for services.smartBasket multi-store split advisor."""
import unittest

from services.smartBasket import suggest_split


def _item(name, price=2.0, qty=1):
    return {"name": name, "price": price, "qty": qty}


def _shop(name, dist, avail, factor=1.0, specialty=False):
    return {
        "id": name.lower().replace(" ", "-"),
        "name": name,
        "dist_km": dist,
        "factor": factor,
        "available_names": avail,
        "is_specialty": specialty,
    }


class TestSuggestSplit(unittest.TestCase):
    def test_prefers_two_stores_for_full_coverage(self):
        items = [
            _item("Milch"),
            _item("Butter"),
            _item("Paneer"),
            _item("Kimchi"),
        ]
        shops = [
            _shop("Aldi", 0.4, ["Milch", "Butter", "Paneer", "Kimchi"], 0.9),
            _shop("REWE", 0.8, ["Milch", "Butter", "Paneer"], 1.0),
            _shop("Go Asia", 0.9, ["Kimchi", "Paneer"], 1.05, specialty=True),
        ]
        plan = suggest_split(items, shops, max_stores=2)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["coverage"], 1.0)
        self.assertEqual(plan["covered_count"], 4)
        # Specialty items should pull in a Fachmarkt even if Aldi lists them
        names = {s["name"] for s in plan["shops"]}
        self.assertIn("Go Asia", names)
        self.assertIn("Aldi", names)
        self.assertEqual(plan["store_count"], 2)

    def test_single_store_when_enough(self):
        items = [_item("Milch"), _item("Butter")]
        shops = [
            _shop("Aldi", 0.4, ["Milch", "Butter"], 0.9),
            _shop("Go Asia", 0.9, ["Kimchi"], 1.1, specialty=True),
        ]
        plan = suggest_split(items, shops)
        self.assertEqual(plan["store_count"], 1)
        self.assertEqual(plan["shops"][0]["name"], "Aldi")
        self.assertEqual(plan["coverage"], 1.0)

    def test_cheaper_factor_wins_on_tie_coverage(self):
        items = [_item("Milch", 1.0), _item("Butter", 1.0)]
        shops = [
            _shop("Dear", 0.5, ["Milch", "Butter"], 1.2),
            _shop("Cheap", 0.6, ["Milch", "Butter"], 0.85),
        ]
        plan = suggest_split(items, shops)
        self.assertEqual(plan["shops"][0]["name"], "Cheap")

    def test_distance_tiebreaker(self):
        items = [_item("Milch"), _item("Butter")]
        shops = [
            _shop("Far", 2.0, ["Milch", "Butter"], 1.0),
            _shop("Near", 0.3, ["Milch", "Butter"], 1.0),
        ]
        plan = suggest_split(items, shops)
        self.assertEqual(plan["shops"][0]["name"], "Near")

    def test_empty_items_returns_none(self):
        self.assertIsNone(suggest_split([], [_shop("Aldi", 0.4, ["Milch"])]))

    def test_empty_shops_returns_none(self):
        self.assertIsNone(suggest_split([_item("Milch")], []))

    def test_uncovered_reported(self):
        items = [_item("Milch"), _item("Trüffel")]
        shops = [_shop("Aldi", 0.4, ["Milch"])]
        plan = suggest_split(items, shops)
        self.assertIn("Trüffel", plan["uncovered"])
        self.assertEqual(plan["covered_count"], 1)

    def test_itemized_breakdown_per_store(self):
        items = [_item("Milch"), _item("Kimchi")]
        shops = [
            _shop("Aldi", 0.4, ["Milch"], 0.9),
            _shop("Go Asia", 1.0, ["Kimchi"], 1.0, specialty=True),
        ]
        plan = suggest_split(items, shops)
        self.assertEqual(plan["store_count"], 2)
        all_names = []
        for s in plan["shops"]:
            self.assertTrue(s["items"])
            self.assertIn("subtotal", s)
            all_names.extend(r["name"] for r in s["items"])
        self.assertCountEqual(all_names, ["Milch", "Kimchi"])


if __name__ == "__main__":
    unittest.main()
