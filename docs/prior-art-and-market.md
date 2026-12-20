# Prior art, gap, and market

## Suffering, quantified

- Yemen: 92.9% of 211 surveyed pharmacists reported significant
  medication shortages; cardiovascular and anti-diabetic medicines
  most affected (Research Square, 2026). Essential medicines were
  available only 52.8% of the time in a Yemen facility survey
  (Mohamed Ibrahim et al. 2020, via Frontiers in Pharmacology 2026).
- Sudan: access disrupted for 95.8% of 118 surveyed pharmacies;
  insulin in stock in fewer than 1 in 8 in some states (Scientific
  Reports 2026).
- Libya: no official national shortage-surveillance system exists;
  originator cardiovascular medicines in 25.6% of Tripoli pharmacies
  (Frontiers in Pharmacology commentary, 2026).
- United States (the snapshot we score): 1,112 current FDA shortage
  listings, 41.6% unavailable or limited, median listing age 2,068
  days — shortages are chronic, not events.

## Prior art and the gap

- Shortage prediction: logistic models on drug characteristics
  (Am J Health-Syst Pharm 2021, C-statistic 0.93 on internal data),
  pharmacy-sales ML in Canada (Health Care Management Science 2023),
  digital-twin frameworks (2024). All stop at risk scores and assume
  purchasing/sales/EHR data a Sanaa, Khartoum or Tripoli facility
  does not have.
- Inventory practice: ABC/VED classification, min-max levels, uniform
  days-of-cover — independent per line, blind to correlated supplier
  failure and expiry waste across the portfolio.
- Gap Ihtiyat fills: structural fragility from public regulator lists
  alone (no facility data needed to start), then a budget-constrained
  buffer portfolio optimiser under correlated interruption, Arabic
  console and wall sheet, self-hosted and offline-capable. Within the
  sources searched, no shipped system combines these; that is a
  documented gap in searched sources, not a world-first claim.

## Payer and livelihood

Payer: hospital/pharmacy-network procurement and NGO medical-supply
programmes that already spend on buffer stock and lose it to expiry
and misallocation. Pricing sketch: free self-hosted core (MIT);
paid deployment, regulator-list localisation (Yemen/Sudan/Libya/Egypt
essential-medicine lists), and formulary onboarding per facility.
Objections answered in faq.md. No customers or revenue are claimed;
a pilot with one facility formulary is the next evidence step and
needs the maintainer's decision before any outreach.
