"""Ihtiyat — medicine-continuity buffer-stock platform.

Original algorithm: IHTIYAT by Sharif Ahmed Mohammed Musaed AL-MAHMODI.
Planning tool only: it allocates buffer stock, it never prescribes,
substitutes or dispenses medicine.
"""
from .domain import BufferPlan, FormularyItem, Substance
from .fragility import FragilityModel, adapted_fragility_index, auc, plain_hhi
from .ihtiyat import compare_plans, evaluate, generate_scenarios, plan_ihtiyat

__version__ = "0.1.0"
__all__ = ["BufferPlan", "FormularyItem", "Substance", "FragilityModel",
           "adapted_fragility_index", "auc", "plain_hhi", "compare_plans",
           "evaluate", "generate_scenarios", "plan_ihtiyat", "__version__"]
