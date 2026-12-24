"""Domain objects for Ihtiyat.

A *substance* is a single active ingredient aggregated over every finished
product that contains it (the unit at which shortages bite).  A *formulary
item* is one line of a facility's own stock list: what it dispenses, how
fast, what a day of cover costs, and how long stock keeps.  Ihtiyat never
stores patient data; a formulary is aggregate demand only.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Substance:
    name: str
    n_labelers: int
    n_products: int
    hhi: float                      # plain Herfindahl over labeler product shares
    injectable: bool
    rx_share: float
    anda_share: float
    n_forms: int
    n_routes: int
    median_marketing_year: float
    in_current_shortage: bool = False
    unavailable_or_limited: bool = False
    top_labeler: str = ""
    therapeutic_categories: tuple = ()

    @property
    def effective_suppliers(self) -> float:
        """1/HHI: the number of equal-sized suppliers this market behaves like."""
        return 1.0 / self.hhi if self.hhi > 0 else float(self.n_labelers)

    def to_dict(self) -> dict:
        return {
            "name": self.name, "n_labelers": self.n_labelers,
            "n_products": self.n_products, "hhi": round(self.hhi, 4),
            "effective_suppliers": round(self.effective_suppliers, 2),
            "injectable": self.injectable, "rx_share": round(self.rx_share, 3),
            "anda_share": round(self.anda_share, 3), "n_forms": self.n_forms,
            "n_routes": self.n_routes,
            "median_marketing_year": self.median_marketing_year,
            "in_current_shortage": self.in_current_shortage,
            "unavailable_or_limited": self.unavailable_or_limited,
            "top_labeler": self.top_labeler,
            "therapeutic_categories": list(self.therapeutic_categories),
        }


@dataclass
class FormularyItem:
    """One stock line a facility must keep alive through a supply shock."""
    name: str
    demand_per_day: float           # patient-days of therapy per day
    unit_cost: float                # cost of one patient-day of stock
    shelf_life_days: float          # stock older than this is waste
    current_stock_days: float = 0.0
    fragility: float = 0.05         # P(supply interruption in horizon)
    supplier: str = ""              # shared supplier => correlated outages
    criticality: float = 1.0        # clinical weight set by the facility
    line_id: str = ""               # stable stock-line id (SKU); optional

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("formulary line name must be non-empty")
        if self.line_id and not self.line_id.strip():
            raise ValueError(f"{self.name}: line_id must be non-empty")
        if self.demand_per_day <= 0:
            raise ValueError(f"{self.name}: demand_per_day must be > 0")
        if self.unit_cost < 0:
            raise ValueError(f"{self.name}: unit_cost must be >= 0")
        if self.shelf_life_days <= 0:
            raise ValueError(f"{self.name}: shelf_life_days must be > 0")
        if not 0.0 <= self.fragility <= 1.0:
            raise ValueError(f"{self.name}: fragility must be in [0, 1]")
        if self.criticality <= 0:
            raise ValueError(f"{self.name}: criticality must be > 0")

    @property
    def day_of_cover_cost(self) -> float:
        return self.demand_per_day * self.unit_cost


@dataclass
class BufferPlan:
    buffer_days: dict = field(default_factory=dict)   # item name -> extra days
    spend: float = 0.0
    budget: float = 0.0
    expected_covered_patient_days: float = 0.0
    expected_interrupted_patient_days: float = 0.0
    worst_decile_interrupted: float = 0.0
    method: str = "ihtiyat"

    def to_dict(self) -> dict:
        return {
            "method": self.method, "budget": round(self.budget, 2),
            "spend": round(self.spend, 2),
            "buffer_days": {k: round(v, 2) for k, v in
                            sorted(self.buffer_days.items()) if v > 0},
            "expected_covered_patient_days":
                round(self.expected_covered_patient_days, 1),
            "expected_interrupted_patient_days":
                round(self.expected_interrupted_patient_days, 1),
            "worst_decile_interrupted_patient_days":
                round(self.worst_decile_interrupted, 1),
        }


def line_keys(items):
    """Stable unique key per formulary line.

    The same medicine legitimately appears several times in one formulary
    (strengths, forms, suppliers) under one generic name, so name alone
    cannot identify a stock line: keying buffers by name collapsed those
    lines into one entry, charging one line's step cost while applying
    the buffer days to every line sharing the name (0.3.0;
    docs/line-identity.json).  An explicit ``line_id`` is honoured and
    must be unique; otherwise the name is used, with ``[2]``, ``[3]``...
    suffixes for repeats.  Unique-name formularies keep name keys
    exactly, so existing plans and reports are unchanged.
    """
    seen_explicit = set()
    for it in items:
        if it.line_id:
            if it.line_id in seen_explicit:
                raise ValueError(f"duplicate line_id {it.line_id!r}")
            seen_explicit.add(it.line_id)
    keys, used = [], set()
    for it in items:
        base = it.line_id or it.name
        key, n = base, 2
        while key in used:
            key = f"{base} [{n}]"
            n += 1
        used.add(key)
        keys.append(key)
    return keys
