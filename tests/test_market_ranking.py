"""Unit tests for services.marketRanking — one ranked list logic."""
import unittest

from services.marketRanking import ShopRankInput, rank_shops


def _shop(name, dist, open_=True, avail=None, has_stock=True, **extra):
    d = {
        "id": name.lower().replace(" ", "-"),
        "name": name,
        "dist_km": dist,
        "is_open": open_,
        "available_names": list(avail or []),
        "has_stock_data": has_stock,
    }
    d.update(extra)
    return d


class TestRankingOrder(unittest.TestCase):
    def test_most_available_first(self):
        shops = [
            _shop("Far", 0.2, avail=["Milch"]),
            _shop("Near-many", 1.5, avail=["Milch", "Butter", "Eier"]),
            _shop("Mid", 0.8, avail=["Milch", "Butter"]),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter", "Eier"])
        self.assertEqual([r["name"] for r in ranked], ["Near-many", "Mid", "Far"])
        self.assertTrue(ranked[0]["is_best_for_list"])
        self.assertFalse(ranked[1]["is_best_for_list"])
        self.assertEqual(ranked[0]["avail_count"], 3)
        self.assertEqual(ranked[0]["avail_total"], 3)

    def test_distance_tiebreaker(self):
        shops = [
            _shop("B-far", 2.0, avail=["Milch", "Butter"]),
            _shop("A-near", 0.5, avail=["Milch", "Butter"]),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter"])
        self.assertEqual(ranked[0]["name"], "A-near")
        self.assertEqual(ranked[1]["name"], "B-far")

    def test_open_before_closed_tiebreaker(self):
        shops = [
            _shop("Closed", 1.0, open_=False, avail=["Milch", "Butter"]),
            _shop("Open", 1.0, open_=True, avail=["Milch", "Butter"]),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter"])
        self.assertEqual(ranked[0]["name"], "Open")
        self.assertEqual(ranked[1]["name"], "Closed")

    def test_does_not_group_by_type(self):
        """Specialty with more matches ranks above supermarket with fewer — no type bias."""
        shops = [
            _shop("REWE", 0.3, avail=["Milch"], type="supermarket"),
            _shop("Go Asia", 1.2, avail=["Milch", "Butter", "Reis"], type="asian"),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter", "Reis"])
        self.assertEqual(ranked[0]["name"], "Go Asia")
        self.assertEqual(ranked[1]["name"], "REWE")


class TestEmptyList(unittest.TestCase):
    def test_empty_list_sorts_by_distance_only(self):
        shops = [
            _shop("Far-open", 3.0, open_=True, avail=[]),
            _shop("Near-closed", 0.4, open_=False, avail=[]),
            _shop("Mid", 1.1, open_=True, avail=[]),
        ]
        ranked = rank_shops(shops, [])
        self.assertEqual([r["name"] for r in ranked], ["Near-closed", "Mid", "Far-open"])
        self.assertEqual(ranked[0]["avail_total"], 0)
        self.assertTrue(ranked[0]["is_best_for_list"])

    def test_empty_list_open_as_secondary(self):
        shops = [
            _shop("Closed", 1.0, open_=False),
            _shop("Open", 1.0, open_=True),
        ]
        ranked = rank_shops(shops, None)
        self.assertEqual(ranked[0]["name"], "Open")


class TestNoSupermarkets(unittest.TestCase):
    def test_specialty_only_area(self):
        shops = [
            _shop("Go Asia", 0.9, avail=["Reis", "Tofu"]),
            _shop("Bereket", 0.5, avail=["Lamm"]),
            _shop("Maedah", 1.4, avail=["Reis", "Dal", "Ghee"]),
        ]
        ranked = rank_shops(shops, ["Reis", "Dal", "Ghee", "Tofu"])
        self.assertEqual(ranked[0]["name"], "Maedah")
        self.assertEqual(len(ranked), 3)
        # No supermarket required — list still ranks
        self.assertTrue(all("REWE" not in r["name"] for r in ranked))


class TestClosedShops(unittest.TestCase):
    def test_closed_still_included(self):
        shops = [
            _shop("Open-few", 0.5, open_=True, avail=["Milch"]),
            _shop("Closed-many", 0.6, open_=False, avail=["Milch", "Butter", "Eier"]),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter", "Eier"])
        self.assertEqual(ranked[0]["name"], "Closed-many")
        self.assertFalse(ranked[0]["is_open"])
        self.assertEqual(len(ranked), 2)

    def test_all_closed_still_ranked(self):
        shops = [
            _shop("A", 2.0, open_=False, avail=["Milch"]),
            _shop("B", 0.3, open_=False, avail=["Milch", "Butter"]),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter"])
        self.assertEqual(ranked[0]["name"], "B")


class TestNoStockData(unittest.TestCase):
    def test_no_stock_counts_as_zero_for_ranking(self):
        shops = [
            _shop("Guess", 0.2, avail=["Milch", "Butter"], has_stock=False),
            _shop("Known", 1.0, avail=["Milch"], has_stock=True),
        ]
        ranked = rank_shops(shops, ["Milch", "Butter"])
        self.assertEqual(ranked[0]["name"], "Known")
        self.assertEqual(ranked[0]["avail_count"], 1)
        self.assertEqual(ranked[1]["avail_count"], 0)


class TestShopRankInput(unittest.TestCase):
    def test_dataclass_input(self):
        ranked = rank_shops(
            [
                ShopRankInput("1", "X", 2.0, True, ("a",), True),
                ShopRankInput("2", "Y", 1.0, True, ("a", "b"), True),
            ],
            ["a", "b"],
        )
        self.assertEqual(ranked[0]["name"], "Y")


if __name__ == "__main__":
    unittest.main()
