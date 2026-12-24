"""Arabic one-page buffer plan sheet for the pharmacy/warehouse wall."""
from __future__ import annotations

from .domain import line_keys


def arabic_plan_sheet(plan, items, facility="منشأة صحية", budget=None):
    by_key = dict(zip(line_keys(items), items))
    lines = [
        f"# خطة احتياطي الأدوية — {facility}",
        "",
        "أداة تخطيط مخزون فقط: لا تصف علاجًا ولا تستبدل قرار الصيدلي أو الطبيب.",
        f"الميزانية: {plan.budget:,.0f} | المنفق: {plan.spend:,.0f} | "
        f"أيام مرضى متوقعة بلا انقطاع: "
        f"{plan.expected_covered_patient_days:,.0f} | "
        f"انقطاع متوقع: {plan.expected_interrupted_patient_days:,.0f} يوم مريض",
        "",
        "| الدواء | مخزون حالي (يوم) | احتياطي إضافي (يوم) | المورد | هشاشة الإمداد |",
        "|---|---|---|---|---|",
    ]
    ranked = sorted(plan.buffer_days.items(), key=lambda kv: -kv[1])
    for name, days in ranked:
        if days <= 0:
            continue
        it = by_key[name]
        lines.append(
            f"| {name} | {it.current_stock_days:.0f} | {days:.0f} | "
            f"{it.supplier or '—'} | {it.fragility:.0%} |")
    unbuffered = [n for n, d in plan.buffer_days.items() if d <= 0]
    if unbuffered:
        lines += ["", "بلا احتياطي إضافي ضمن هذه الميزانية: "
                  + "، ".join(sorted(unbuffered))]
    lines += ["", "راجع الخطة عند تغيّر المورد أو السعر أو قائمة النقص، "
              "وتحقق من تاريخ الصلاحية قبل الشراء."]
    return "\n".join(lines) + "\n"
