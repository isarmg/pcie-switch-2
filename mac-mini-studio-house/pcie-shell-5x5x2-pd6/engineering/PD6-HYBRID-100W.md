# PD6 100 W USB-C + notebook-style battery assist

This is the new input design baseline, superseding the previous 240 W-port
contracts in study files (mechanical geometry unaffected). USB-C Sink 20 V /
5 A with a 5 A electronically marked cable, with negotiated 3 A fallback
in the model. EPR is not required for this 100 W port. Local current guard
is 4.8 A with a 5 A contract and 2.8 A with a 3 A contract. The guard is a
programming target, not calibrated tolerance proof or a pass on PD compliance.

```
20 V PD input --> negotiated input gate / current sense / reverse block --> SYS bus --> CPU, SSD and aux DC-DC
                                                                            ^
                                                                            |
4S2P pack / independent BMS <--> monitored hybrid charger / boost path -----+
```

TI BQ24800 is a candidate for the 4S SMBus-controlled charge and hybrid
power topology. TI explicitly documents supplementing the adapter using
boosted battery energy and battery-only boost:
https://www.ti.com/lit/ds/symlink/bq24800.pdf .
The device is not the PD sink controller; port policy, cable/contracts
and no-backfeed protection must be implemented independently. The charging
controller/inductor/FETs stay on the main PCB. The 19 mm battery tier is
only cells and independent pack protection. P28A standard charging
2.8 A per cell and 4.2 V maximum charge voltage reference:
https://www.molicel.com/wp-content/uploads/INR18650P28A_1.3_Product-Data-Sheet-of-INR-18650-P28A-80093.pdf .
Candidate 4S2P nominal 14.4 V, charge voltage up to 16.8 V; charging
current cap 5.6 A at pack level with actual lowest cell-group/NTC, current
imbalance and termination validation. Charge direction always disabled
before battery boost. No assumption of a perfectly balanced parallel
current split when selecting interconnect, heat limits or BMS.

Engineering guard cases, not validated hardware settings:

| Mode | Example with proposed policy |
|---|---|
| 200 W at SYS, nominal cable and pack | ~96 W into USB-C, ~115 W / 8.0 A from battery; no charge |
| 200 W at SYS, 19 V at port, 11.6 V pack | ~126 W / 10.84 A from battery, assum. 88% assist and 98% adapter path |
| Same case, after illustrative 60 s peak allowance | 8 A pack clamp gives ~171 W SYS, so reduce CPU and drive activity |
| Adapter loss | Immediate target <=100 W SYS, <=8 A; at low pack example ~82 W SYS; bus hold-up time untested |
| 20 W SYS, 14.4 V pack | ~67 W charge terminal output, no simultaneous discharge |
| 5 W SYS, nominal pack | Up to 80 W charger output if BMS/CV allows |
| Weak cell-group, BMS discharge inhibit, or low reserve SOC with PD | PAUSE battery assistance; bound power by available PD, not processor software alone |

A 12 A short peak/8 A sustained ceiling, 60 s, 25% plugged-in reserve,
11.6 V pack/2.9 V weakest group, and >=19 V at the input are early
policy assumptions for testing, not cell limits/product ratings. In
battery-only mode permitted by BMS, the firmware target is limited to
100 W SYS and 8 A; avoid relying on firmware alone for under-voltage,
input overcurrent, output fault or reverse current. Continuous boost
operation across battery SOC, cell heating, pack series resistance,
startup, cable contract changes and load steps must all be characterized.
A real config needs validated independent overcurrent thresholds, fast
hardware power-limit signaling, storage shutdown and brownout sequencing;
this is not an executable battery-controller firmware.

Use a dedicated regulated 12 V SSD supply stable across the actual
battery-only SYS range; never assume straight-through from a four-series
pack supplies a stable 12 V. Concurrent 50 W CPU + 6×25 W drives + platform
losses can exceed the illustrative 200 W SYS case, so set load budgets
at the SYS boundary, not as a sum that ignores VRM/PD/boost losses.
Hybrid conversion heat is ~9 to 15 W in the example states, additional
to internal battery dissipation and other PCB/VRM heating; revisit the
dual-chamber thermal model and battery air path. 200 W refrigeration
remains a separate dock limit.

## Reproduce

`node pd6-hybrid-100w.cjs > pd6-hybrid-100w.json`.
13 named checks and 768 crossed numerical input states pass. Verifies
algebraic balances and policy cases only. No circuit transient, FET /
inductor qualification, safety approval, physical pack, software rollout or
actual charge/discharge test is claimed.
