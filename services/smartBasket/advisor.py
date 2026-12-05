"""
Suggest a 1–2 store split that covers the ticked shopping list.

Ranking for a candidate set of shops:
  1) coverage (more items covered is better)
  2) estimated basket cost (lower better)
  3) total travel distance of chosen shops (lower better)

Does not invent stock — only uses each shop's available_names.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Tuple


@dataclass
class SplitItem:
    name: str
    price: float = 1.49
    qty: int = 1


@dataclass
class SplitShop:
    id: str
    name: str
    dist_km: float = 1.0
    factor: float = 1.0
    available_names: Sequence[str] = field(default_factory=tuple)
    is_specialty: bool = False
    raw: Any = None


def _norm(s: str) -> str:
    return str(s or "").strip().lower()


def _avail_set(shop: SplitShop) -> set:
    return {_norm(n) for n in (shop.available_names or ()) if str(n).strip()}


def _as_shop(s: SplitShop | Mapping[str, Any]) -> SplitShop:
    if isinstance(s, SplitShop):
        return s
    m = dict(s)
    dist = m.get("dist_km", m.get("distKm", m.get("distNum", 1.0)))
    try:
        dist_f = float(dist) if dist is not None else 1.0
    except (TypeError, ValueError):
        dist_f = 1.0
    factor = m.get("factor", 1.0)
    try:
        factor_f = float(factor) if factor is not None else 1.0
    except (TypeError, ValueError):
        factor_f = 1.0
    avail = m.get("available_names", m.get("availableNames", ())) or ()
    return SplitShop(
        id=str(m.get("id") or m.get("name") or ""),
        name=str(m.get("name") or m.get("shopName") or ""),
        dist_km=dist_f,
        factor=factor_f,
        available_names=tuple(avail),
        is_specialty=bool(m.get("is_specialty", m.get("isSpecialty", False))),
        raw=m,
    )


def _as_item(it: SplitItem | Mapping[str, Any]) -> SplitItem:
    if isinstance(it, SplitItem):
        return it
    m = dict(it)
    try:
        price = float(m.get("price") or m.get("basePrice") or 1.49)
    except (TypeError, ValueError):
        price = 1.49
    try:
        qty = int(m.get("qty") or 1)
    except (TypeError, ValueError):
        qty = 1
    return SplitItem(name=str(m.get("name") or ""), price=price, qty=max(1, qty))


_SPECIALTY_ITEM_KEYS = (
    "ziege", "goat", "mutton", "halal", "lamm",
    "paneer", "okra", "bhindi", "atta", "ghee", "masala", "papad", "karela", "methi",
    "kimchi", "miso", "ramen", "udon", "sake", "mirin", "nori", "gochujang", "matcha", "edamame",
    "plantain", "kochbanane", "maniok", "yams", "trüffel", "tempeh", "seitan", "basmati",
)


def _is_specialty_item(name: str) -> bool:
    low = _norm(name)
    return any(k in low for k in _SPECIALTY_ITEM_KEYS)


def _evaluate(
    items: Sequence[SplitItem],
    shops: Sequence[SplitShop],
) -> MutableMapping[str, Any]:
    """Assign each item to the cheapest covering shop among `shops`."""
    shop_avails = [(s, _avail_set(s)) for s in shops]
    assignments: List[Dict[str, Any]] = []
    uncovered: List[str] = []
    cost = 0.0
    by_store: Dict[str, List[Dict[str, Any]]] = {s.name: [] for s in shops}

    for it in items:
        key = _norm(it.name)
        prefer_fach = _is_specialty_item(it.name)
        candidates = []
        for s, avail in shop_avails:
            if key in avail:
                line = round(it.price * s.factor * it.qty, 2)
                candidates.append((line, s.dist_km, s))
        if not candidates:
            uncovered.append(it.name)
            continue
        if prefer_fach:
            fach_only = [c for c in candidates if c[2].is_specialty]
            if fach_only:
                candidates = fach_only
        candidates.sort(key=lambda t: (t[0], t[1], t[2].name.lower()))
        line, _, shop = candidates[0]
        cost += line
        row = {
            "name": it.name,
            "qty": it.qty,
            "price": it.price,
            "line_total": line,
            "store": shop.name,
            "store_id": shop.id,
        }
        assignments.append(row)
        by_store.setdefault(shop.name, []).append(row)

    # Drop empty store buckets from the plan presentation order
    stores_used = [s for s in shops if by_store.get(s.name)]
    coverage = (len(items) - len(uncovered)) / len(items) if items else 1.0
    dist_total = round(sum(s.dist_km for s in stores_used), 3)
    specialty_fit = 0
    for row in assignments:
        if not _is_specialty_item(row["name"]):
            continue
        shop = next((s for s in stores_used if s.name == row["store"]), None)
        if shop and shop.is_specialty:
            specialty_fit += 1
    return {
        "shops": [
            {
                "id": s.id,
                "name": s.name,
                "dist_km": s.dist_km,
                "factor": s.factor,
                "is_specialty": s.is_specialty,
                "items": by_store.get(s.name, []),
                "subtotal": round(sum(r["line_total"] for r in by_store.get(s.name, [])), 2),
            }
            for s in stores_used
        ],
        "assignments": assignments,
        "uncovered": uncovered,
        "coverage": round(coverage, 4),
        "covered_count": len(items) - len(uncovered),
        "total_count": len(items),
        "estimated_total": round(cost, 2),
        "dist_total": dist_total,
        "store_count": len(stores_used),
        "specialty_fit": specialty_fit,
    }


def suggest_split(
    items: Iterable[SplitItem | Mapping[str, Any]],
    shops: Iterable[SplitShop | Mapping[str, Any]],
    *,
    max_stores: int = 2,
    candidate_limit: int = 10,
) -> Optional[MutableMapping[str, Any]]:
    """
    Return the best 1..max_stores plan, or None if no items/shops.
    Also includes single-best for savings comparison.
    """
    item_list = [_as_item(i) for i in (items or ()) if _norm(_as_item(i).name)]
    shop_list = [_as_shop(s) for s in (shops or ()) if _as_shop(s).name]
    if not item_list or not shop_list:
        return None

    # Pre-score shops by how many list items they carry
    scored = []
    for s in shop_list:
        avail = _avail_set(s)
        hit = sum(1 for it in item_list if _norm(it.name) in avail)
        scored.append((hit, s.dist_km, s))
    scored.sort(key=lambda t: (-t[0], t[1], t[2].name.lower()))
    majors = [t for t in scored if not t[2].is_specialty and t[0] > 0]
    specs = [t for t in scored if t[2].is_specialty and t[0] > 0]
    top: List[SplitShop] = []
    seen = set()

    def _push(shop: SplitShop) -> None:
        if not shop.name or shop.name in seen:
            return
        seen.add(shop.name)
        top.append(shop)

    for t in majors[: max(3, candidate_limit * 3 // 5)]:
        _push(t[2])
    for t in specs[: max(3, (candidate_limit + 1) // 2)]:
        _push(t[2])
    for t in scored:
        if len(top) >= candidate_limit + 2:
            break
        if t[0] > 0:
            _push(t[2])
    if len(top) < 2:
        for t in scored[: max(2, candidate_limit)]:
            _push(t[2])

    candidates: List[MutableMapping[str, Any]] = []

    # Singles
    for s in top:
        candidates.append(_evaluate(item_list, [s]))

    # Pairs (and limited triples if max_stores >= 3)
    for k in range(2, max_stores + 1):
        for combo in combinations(top, k):
            candidates.append(_evaluate(item_list, list(combo)))

    def rank_key(plan: Mapping[str, Any]):
        return (
            -float(plan.get("coverage") or 0),
            -int(plan.get("specialty_fit") or 0),
            float(plan.get("estimated_total") or 0),
            float(plan.get("dist_total") or 0),
            int(plan.get("store_count") or 99),
        )

    candidates.sort(key=rank_key)
    best = candidates[0]
    singles = [c for c in candidates if c.get("store_count") == 1]
    singles.sort(key=rank_key)
    single_best = singles[0] if singles else None

    savings_vs_single = 0.0
    if single_best and best.get("store_count", 1) >= 1:
        # Prefer framing as savings vs a worse single that leaves gaps —
        # if coverage equal, compare cost; else note coverage gain.
        if best["coverage"] > single_best["coverage"]:
            savings_vs_single = 0.0  # coverage win, not €
        else:
            savings_vs_single = round(
                max(0.0, float(single_best["estimated_total"]) - float(best["estimated_total"])),
                2,
            )

    out = dict(best)
    out["single_best"] = single_best
    out["savings_vs_single"] = savings_vs_single
    out["coverage_gain"] = round(
        float(best["coverage"]) - float(single_best["coverage"] if single_best else 0),
        4,
    )
    return out
