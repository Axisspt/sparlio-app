"""
One ranked list of shops in the search radius.

Sort order (strict):
  1) most ticked items available (descending)
  2) nearest (ascending distance)
  3) open before closed

Empty ticked list → distance only (then open before closed).
Does NOT sort or group by shop type.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, List, Mapping, MutableMapping, Optional, Sequence


@dataclass
class ShopRankInput:
    id: str
    name: str
    dist_km: float
    is_open: bool = True
    available_names: Sequence[str] = field(default_factory=tuple)
    # When False, shop has no stock data — avail count treated as 0 for ranking
    # (display layer shows "Hat vermutlich…" instead of exact counts).
    has_stock_data: bool = True
    raw: Any = None


def _norm_name(s: str) -> str:
    return str(s or "").strip().lower()


def _avail_count(shop: ShopRankInput, ticked: Sequence[str]) -> int:
    if not ticked:
        return 0
    if not shop.has_stock_data:
        return 0
    avail = {_norm_name(n) for n in (shop.available_names or ())}
    return sum(1 for t in ticked if _norm_name(t) in avail)


def rank_shops(
    shops: Iterable[ShopRankInput | Mapping[str, Any]],
    ticked_item_names: Optional[Sequence[str]] = None,
) -> List[MutableMapping[str, Any]]:
    """
    Return shops sorted for the Märkte one-list UI.

    Each output dict includes original fields plus:
      avail_count, avail_total, rank_index, is_best_for_list
    """
    ticked = [str(n).strip() for n in (ticked_item_names or ()) if str(n).strip()]
    empty_list = len(ticked) == 0

    normalized: List[ShopRankInput] = []
    for s in shops or ():
        if isinstance(s, ShopRankInput):
            normalized.append(s)
            continue
        m = dict(s)
        dist = m.get("dist_km", m.get("distKm", m.get("distNum", 9999)))
        try:
            dist_f = float(dist) if dist is not None else 9999.0
        except (TypeError, ValueError):
            dist_f = 9999.0
        is_open = m.get("is_open", m.get("isOpenNow", m.get("isOpen", True)))
        avail = m.get("available_names", m.get("availableNames", ())) or ()
        has_stock = m.get("has_stock_data", m.get("hasStockData", True))
        if has_stock is None:
            has_stock = True
        normalized.append(
            ShopRankInput(
                id=str(m.get("id") or m.get("name") or ""),
                name=str(m.get("name") or ""),
                dist_km=dist_f,
                is_open=bool(is_open),
                available_names=tuple(avail),
                has_stock_data=bool(has_stock),
                raw=m,
            )
        )

    def sort_key(shop: ShopRankInput):
        avail_n = _avail_count(shop, ticked)
        if empty_list:
            # Distance only, then open before closed
            return (shop.dist_km, 0 if shop.is_open else 1, shop.name.lower())
        # Most available first → nearest → open before closed
        return (-avail_n, shop.dist_km, 0 if shop.is_open else 1, shop.name.lower())

    ordered = sorted(normalized, key=sort_key)
    out: List[MutableMapping[str, Any]] = []
    total = len(ticked)
    for idx, shop in enumerate(ordered):
        base: MutableMapping[str, Any]
        if isinstance(shop.raw, dict):
            base = dict(shop.raw)
        else:
            base = {
                "id": shop.id,
                "name": shop.name,
                "dist_km": shop.dist_km,
                "is_open": shop.is_open,
                "available_names": list(shop.available_names),
                "has_stock_data": shop.has_stock_data,
            }
        avail_n = _avail_count(shop, ticked)
        base["avail_count"] = avail_n
        base["availCount"] = avail_n
        base["avail_total"] = total
        base["availTotal"] = total
        base["rank_index"] = idx
        base["is_best_for_list"] = idx == 0 and len(ordered) > 0
        base["isBestForList"] = base["is_best_for_list"]
        # Keep normalized fields for consumers
        base.setdefault("id", shop.id)
        base.setdefault("name", shop.name)
        base["dist_km"] = shop.dist_km
        base["distKm"] = shop.dist_km
        base["is_open"] = shop.is_open
        base["isOpenNow"] = shop.is_open
        base["has_stock_data"] = shop.has_stock_data
        base["hasStockData"] = shop.has_stock_data
        out.append(base)
    return out
