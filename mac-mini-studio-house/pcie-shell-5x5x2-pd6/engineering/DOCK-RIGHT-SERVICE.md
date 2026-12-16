# Right-only vertical fascia (active dock layout study)

200 × 200 × 100 mm including hidden 15 mm bottom gap. Front, left and rear
walls are blank. Bottom inlets stay separate, vents and both buttons plus
C14 and EPR USB-C output are all on the right. Dock own button controls the
dock; other button starts the host only. Predicated on 48 V EPR and the
200 W cold plate requirement. Does not add a button to the host.

The PSU fan moves 40 mm inward; its outlet becomes above the isolated
service strip, leaving the two condenser outlet positions unchanged.
Electrical panel below the outlet reserves a 27.5 mm × 20 mm nominal
SCHURTER C14 cutout envelope (6100‑4 family; manufacturer radius/tolerance
and panel capture not implemented), one USB-C and two untouched low-voltage
buttons. Body, electrical separation cartouches and panel are placeholders.
Wiring, actual cord end, PE, fuse, inlet filter, strain relief, fan outlet duct
transition, grille finger guarding and mains certification remain unverified.
Supplier inlet drawing: https://us.schurter.com/pdf/english/typ_6100-4.pdf .

Measured-flow design targets are 23 CFM in the PSU outlet and 30 + 30 CFM
at the condenser outlets. Gross apertures 25.20 / 37.20 / 37.20 cm².
At hypothetical 65% grille free area speeds are 6.63 m/s PSU and 5.86 m/s
each condenser exit; this merits an airflow/noise test, not a claim of
performance. Include mated cables and duct pressure, not only grille losses,
when validating inlet temperature and airflow. Cold top has no airflow grille.

Run `python dock_right_service.py` with CadQuery. It checks three blank walls,
nonintersecting panel apertures and independent device/partition envelopes;
reopens 11 STEP solids. The simple three-wall proof excludes the deliberately
cut bottom region and checks all three vertical wall extents between
Z19 and Z97. This is not a production model.
