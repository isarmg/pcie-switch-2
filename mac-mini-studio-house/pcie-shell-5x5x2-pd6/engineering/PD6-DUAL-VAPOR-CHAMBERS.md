# Two separate 2 mm sealed vapor chambers, PD6 host candidate

The latest configuration substitutes two full layer parts, not heat pipes
stacked on solid copper: one at service Z 31.6–33.6 mm (CPU/lower drive
bay), one at Z 39.6–41.6 mm (between E1.S layers). The two existing
6 mm drive tiers, 19 mm cell bay, 1 mm battery-facing board backing, 3 mm
G4 enclosure and 50.8 mm external height remain. The model is exported in
SSD-down dock orientation.

The G4 perimeter setbacks, two rear USB-C exclusions and E1.S cutouts
are modeled as **full-depth factory outer contour setbacks**, not
a permission to mill into a stocked or finished chamber. Vendor must qualify
rim seal land, internal supports, mounting and wick technology. Do not
drill or cut the as-built chamber. If a capacitor intrudes into the selected
planar envelope, use a supplier-approved outer setback or revise the stack;
no blind recess in the finished chamber. Current SSD capacitor/thermal-pad
height map and actual material package are unavailable.

Dry-face heat collectors are proposed ahead of and behind the SSDs, with a
nominal contact envelope of 220 mm² each. They are not modeled as welded
into the chamber; real contact interfaces, assembly loads and creepage‑clearance
requirements remain open. Shell and drive receptacles are unchanged.
Vendor sources confirm that [2 mm custom vapor chambers exist](https://celsiainc.com/custom-heatsink-development/custom-vapor-chamber-manufacturing/);
they do not validate this notched shape, heat rating or orientation.
Qualify worst SSD-down operation, near-CPU heat density, intermediate/edge
heat rejection, device-to-chamber contact, and the complete dock interface.
Do not reuse the numerical temperatures from the earlier solid copper
thermal network as predicted performance of this option.

Reproduce and reopen:
`python pd6_dock_mount.py --with-vapor-chambers --out /tmp/pd6-vc`.
Output STEP is an external fit model, not the commercial chamber construction.

The space above the middle vapor chamber around the upper E1.S is occupied
by two solid copper infills of 6.2 mm nominal height (Z41.6–47.8). All three
lateral insertion lanes are joined into a service corridor, leaving upper
SSD bodies, side sockets and nominal side clearance open rather than trapping
the cards or creating fragile sub-mm copper webs. Geometry asserts that
both infills reach the cold lid and middle chamber at nonzero face area.
Actual interface material, loading, flatness and retention remain open.
