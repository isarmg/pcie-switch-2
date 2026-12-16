# PD6 dock: split right-exhaust duct, packaging concept

Run `python duct_concept.py` with CadQuery 2.7 to generate the STEP. The two
ducts are split from their individual bottom filter windows to their
right-side outlets by a full-height dogleg partition. Desk Z0, underside
Z15, top Z100; left-front origin. Use separate exhaust passages and
closed-cell perimeter gaskets around the condenser and fans; no gap that
lets outlet air recirculate to either duct. Filters should be separately
removable from the underside without disturbing the mains cage; account for
filter thickness and holders. Give the PSU its own isolated cage, and use
the compressor's provisional clearance block only for packaging. Keep the
evaporator isolated above the hot compartment. The shell is simplified;
rounding, service latches, cold-plate pocket, actual tubing, and radiused
turning-guide inserts remain unmodeled. Do not treat the partition STEP as
an airtight/wet-system or mains-rated design.

| Target at 35°C | Condenser branch | PSU branch |
|---|---:|---:|
| Measured flow through installed parts | 60 CFM (0.02832 m³/s) | 23 CFM (0.01085 m³/s) |
| Gross bottom window area | 79.9 cm² | 77.3 cm² |
| Gross window face velocity | 3.55 m/s | 1.40 m/s |
| At assumed 65% net free area | 5.46 m/s | 2.16 m/s |
| Dynamic pressure at that net velocity (air ≈1.15 kg/m³) | 17.1 Pa | 2.7 Pa |

The calculated dynamic pressures are not filter or core pressure drops.
The full peripheral 15 mm desk gap is nominally 120 cm² before legs;
at 83 CFM it's ~3.27 m/s assuming all four sides open. Carpet, reduced
approach clearance, and partially obstructed sides make this worse. Use
gasketed large-area filters and radius the bottom-to-right turn. Measure
separately filter clean/loaded, coil and grille pressure drop and use
fan P-Q curves at operating RPM (two condenser fans in parallel); fit
turning guides only after checking installed air distribution. At 60 CFM
and a 15 K air rise, heat transported is about 490 W, using 35°C air.
That only validates the airflow heat balance, not refrigerant exchange
capacity. Require at least 240 W evaporator heat lift plus simultaneous
240 W PD at 35°C, including failure cutoff and condensation control.

No fan or condenser performance validation, released mains safety or
compressor approval. The block is just a 99×56×66 mm candidate envelope.
