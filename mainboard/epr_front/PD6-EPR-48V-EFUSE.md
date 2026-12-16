# PD6 host EPR-only 48 V main-bus eFuse subassembly

This standalone sheet is **downstream of a qualified EPR input isolation and
reverse-current barrier**, not directly connected to the USB-C receptacle.
Its input is EPR_VBUS_AUTH. Its output feeds only the eventual EPR buck.
AON supervisor drives EPR_EN high after the EPR contract, cable and fault
gates are all valid. Its driver must actively bring EN low on contract
loss; the default 10 kΩ pull-down is a backup for high impedance. No 20 V
SPR main-power route on this sheet (intentionally fails UVLO). Any lower
power housekeeping or fallback uses a separate isolated input path.

- Exact eFuse IC: TI [TPS26630RGER](https://www.ti.com/lit/ds/symlink/tps2663.pdf)
  VQFN RGE with grounded exposed pad and both input/output pins wired.
  This is the single-current-limit variant with programmable OVP,
  not the other family's fixed 35/39 V clamps or 2x pulse mode.
- UV/OV dividers 332k/10k and 442k/10k use 1% parts and account for datasheet
  reference and leakage extremes with independent corner combinations.
  UVLO rising 39.40–42.73 V; OVP rising 52.06–56.49 V. Recovery hysteresis
  means an OVP event need not recover at the upper active EPR voltage.
- RILIM 3.32k nominal gives ~5.42 A; modeling with +/-8% inferred
  engineering allowance gives approximately 4.98–5.86 A. **Not a specified
  tolerance at this exact R and not the 5 A PD contract limiter.**
  The downstream buck still needs its own measured closed-loop input guard
  below the port contract and independent hardware protection. MODE open
  is latch-off under overload/thermal faults; board supervisor determines
  permitted restart. PGTH is grounded to disable fast recovery.
- Nominal 10 nF drive capacitor, swept 8–12 nF effective, yields 6.64–13.81 ms
  at 48 V; ideal capacitive current <=0.159 A for 22 uF effective with the
  converter off. These are ramp-slope calculations, not hot-plug tests.
  Datasheet worst specified hot Rds(on) gives ~1.22 W at 4.8 A. Layout,
  copper area, thermal vias and pulse SOA need measurement.
- Upstream power, AON rail and ground flags express interface contracts for
  ERC. FLT is open drain with 10 kΩ to AON_3V3, telemetry only. No external
  blocking FET is included on this sheet; IN_SYS and IN are tied per TI
  application. Its separate reverse-current barrier must be validated across
  a live battery and dead adapter. The input carrier must bound eFuse pins
  within rated operating/absolute maximum and transient envelope; not
  proven by the calculated OVP threshold.

Reproduce in this directory using KiCad 10:
```
python epr_front_design.py
kicad-cli sch export netlist --format kicadxml -o /tmp/epr.xml PD6-EPR-48V-eFuse.kicad_sch
python epr_front_design.py --verify /tmp/epr.xml
kicad-cli sch erc --exit-code-violations -o /tmp/epr-erc.txt PD6-EPR-48V-eFuse.kicad_sch
```
For isolated CLI verification, register the generated PD6_EPR symbol library
globally in a temporary XDG KiCad directory with an absolute URI (project
sym-lib-table is also provided). Verified 0 errors, 0 warnings there,
and XML 10 nets / 34 non-placeholder pins checked. The native editable
schematic, generator and collateral are provided; this is **not** a pcb,
production BOM, assembled sample, hot-plug/reverse power result or certified
electrical design.
