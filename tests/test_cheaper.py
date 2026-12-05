"""Unit tests for cheaper-elsewhere market data logic and API fallbacks."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

# Project root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from services.marketData.base import Market
from services.marketData.cheaper import find_cheaper_for_item, find_cheaper_for_items, MAX_DIST_KM
from services.marketData.config import reset_provider_cache
from services.marketData.simulated import SimulatedProvider, haversine_km
from services.marketData.units import detect_unit, units_comparable


class FakeProvider(SimulatedProvider):
    """Controllable provider for edge-case tests."""

    def __init__(self):
        super().__init__(cache_ttl=60)
        self._price = {}
        self._avail = {}
        self._open = {}
        self._markets = []

    def set_markets(self, markets):
        self._markets = markets

    def set_price(self, item, market_id, price, unit="stk"):
        self._price[(item.lower(), market_id)] = (price, unit)

    def set_avail(self, item, market_id, status):
        self._avail[(item.lower(), market_id)] = status

    def set_open(self, market_id, is_open):
        self._open[market_id] = is_open

    def list_nearby_markets(self, address, lat=None, lon=None, radius_km=5.0):
        return list(self._markets)

    def get_price(self, item, market):
        from services.marketData.base import PriceQuote

        key = (item.lower(), market.id)
        if key in self._price:
            p, u = self._price[key]
            return PriceQuote(price=p, unit=u)
        return super().get_price(item, market)

    def get_availability(self, item, market):
        from services.marketData.base import AvailabilityQuote

        key = (item.lower(), market.id)
        if key in self._avail:
            return AvailabilityQuote(status=self._avail[key])
        return super().get_availability(item, market)

    def get_opening_hours(self, market, at=None):
        from services.marketData.base import OpeningHours

        if market.id in self._open:
            o = self._open[market.id]
            return OpeningHours(is_open=o, label="Geöffnet" if o else "Geschlossen")
        return super().get_opening_hours(market, at)


def _m(mid, name, chain, lat, lon, dist=0.5):
    return Market(id=mid, name=name, chain=chain, lat=lat, lon=lon, dist_km=dist)


class TestUnits(unittest.TestCase):
    def test_detect_milk_liter(self):
        self.assertEqual(detect_unit("Vollmilch 1L"), "l")

    def test_units_mismatch(self):
        self.assertFalse(units_comparable("l", "kg"))


class TestCheaperLogic(unittest.TestCase):
    def setUp(self):
        self.p = FakeProvider()
        self.origin = (52.5, 13.4)
        self.chosen = _m("chosen", "REWE", "rewe", 52.5, 13.4, 0.0)
        self.lidl = _m("lidl1", "Lidl", "lidl", 52.501, 13.401, 0.5)
        self.aldi = _m("aldi1", "Aldi", "aldi", 52.502, 13.402, 0.7)
        self.far = _m("far1", "Penny", "penny", 52.53, 13.45, 3.5)
        self.p.set_markets([self.chosen, self.lidl, self.aldi, self.far])

    def test_cheaper_found(self):
        self.p.set_avail("Butter", "chosen", "available")
        self.p.set_price("Butter", "chosen", 2.50, "stk")
        self.p.set_avail("Butter", "lidl1", "available")
        self.p.set_price("Butter", "lidl1", 2.10, "stk")
        self.p.set_open("lidl1", True)
        r = find_cheaper_for_item(
            self.p, "Butter", self.chosen, self.p._markets, *self.origin, origin_address="Berlin"
        )
        self.assertIsNotNone(r.cheaper)
        self.assertEqual(r.cheaper.market_name, "Lidl")
        self.assertAlmostEqual(r.cheaper.price, 2.10)
        self.assertAlmostEqual(r.cheaper.diff, 0.40)

    def test_nothing_cheaper(self):
        self.p.set_avail("Butter", "chosen", "available")
        self.p.set_price("Butter", "chosen", 1.00, "stk")
        self.p.set_avail("Butter", "lidl1", "available")
        self.p.set_price("Butter", "lidl1", 1.50, "stk")
        self.p.set_avail("Butter", "aldi1", "available")
        self.p.set_price("Butter", "aldi1", 1.40, "stk")
        r = find_cheaper_for_item(
            self.p, "Butter", self.chosen, self.p._markets, *self.origin
        )
        self.assertIsNone(r.cheaper)

    def test_missing_item_found_elsewhere(self):
        self.p.set_avail("Avocado", "chosen", "none")
        self.p.set_price("Avocado", "chosen", 1.49, "stk")
        self.p.set_avail("Avocado", "aldi1", "available")
        self.p.set_price("Avocado", "aldi1", 1.20, "stk")
        self.p.set_open("aldi1", True)
        r = find_cheaper_for_item(
            self.p, "Avocado", self.chosen, self.p._markets, *self.origin
        )
        self.assertIsNotNone(r.cheaper)
        self.assertEqual(r.cheaper.market_name, "Aldi")
        self.assertIsNone(r.cheaper.diff)

    def test_unit_mismatch(self):
        self.p.set_markets([self.chosen, self.lidl])
        self.p.set_avail("Milch", "chosen", "available")
        self.p.set_price("Milch", "chosen", 1.19, "l")
        self.p.set_avail("Milch", "lidl1", "available")
        self.p.set_price("Milch", "lidl1", 0.99, "kg")  # incomparable
        r = find_cheaper_for_item(
            self.p, "Milch|l", self.chosen, [self.chosen, self.lidl], *self.origin
        )
        # lidl unit kg vs item l → skip; no other candidate
        self.assertIsNone(r.cheaper)

    def test_prefer_open_over_closed(self):
        self.p.set_avail("Eier", "chosen", "available")
        self.p.set_price("Eier", "chosen", 3.00, "stk")
        self.p.set_avail("Eier", "lidl1", "available")
        self.p.set_price("Eier", "lidl1", 2.00, "stk")
        self.p.set_open("lidl1", False)
        self.p.set_avail("Eier", "aldi1", "available")
        self.p.set_price("Eier", "aldi1", 2.20, "stk")
        self.p.set_open("aldi1", True)
        r = find_cheaper_for_item(
            self.p, "Eier", self.chosen, self.p._markets, *self.origin
        )
        self.assertIsNotNone(r.cheaper)
        self.assertEqual(r.cheaper.market_name, "Aldi")
        self.assertTrue(r.cheaper.is_open)

    def test_market_over_2km_excluded(self):
        self.p.set_markets([self.chosen, self.far])
        self.p.set_avail("Brot", "chosen", "available")
        self.p.set_price("Brot", "chosen", 2.00, "stk")
        self.p.set_avail("Brot", "far1", "available")
        self.p.set_price("Brot", "far1", 1.00, "stk")
        self.p.set_open("far1", True)
        # Force distance > 2 km via provider get_distance (haversine on coords)
        d = haversine_km(self.origin[0], self.origin[1], self.far.lat, self.far.lon)
        self.assertGreater(d, MAX_DIST_KM)
        r = find_cheaper_for_item(
            self.p, "Brot", self.chosen, [self.chosen, self.far], *self.origin
        )
        self.assertIsNone(r.cheaper)


class TestSimulatedIntegration(unittest.TestCase):
    def test_find_cheaper_payload_shape(self):
        reset_provider_cache()
        os.environ["MARKET_DATA_PROVIDER"] = "simulated"
        reset_provider_cache()
        p = SimulatedProvider(cache_ttl=60)
        out = find_cheaper_for_items(
            p,
            items=["Milch", "Butter"],
            address="Sewanstraße 177, Berlin",
            chosen="REWE",
            lat=52.4964,
            lon=13.5121,
        )
        self.assertEqual(out["dataSource"], "simulated")
        self.assertIn("updatedAt", out)
        self.assertIn("items", out)
        self.assertIn("Milch", out["items"])


class TestApiFallback(unittest.TestCase):
    def test_endpoint_failure_returns_empty_items(self):
        """If provider blows up, API should still return a JSON body with empty items."""
        from fastapi.testclient import TestClient
        from cheaper_api import router
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)

        with mock.patch("cheaper_api._run_cheaper", side_effect=RuntimeError("boom")):
            res = client.get("/api/cheaper", params={"items": "Milch", "address": "Berlin"})
        self.assertEqual(res.status_code, 500)
        body = res.json()
        self.assertEqual(body.get("items"), {})
        self.assertIn("error", body)

    def test_validation_requires_items(self):
        from fastapi.testclient import TestClient
        from cheaper_api import router
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        res = client.get("/api/cheaper", params={"address": "Berlin"})
        self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
