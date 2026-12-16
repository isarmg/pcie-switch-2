# PD6 host thermal feasibility: first-pass RC sensitivity

This model represents the inverted Mac mini–sized host, 127 × 127 × 50.8 mm, with its SSD lid against the docking cold plate. It is not a measurement, CFD, FEA, certification, or an approved temperature limit. Representative temperature nodes are not NAND, controller, silicon junction, or hottest-cell readings. Firmware and enclosure geometry do not yet implement every thermal link explored here.

## Run

With Python 3.10+ and NumPy, run:

```sh
python pd6_thermal_network.py --output pd6-thermal-network.json
```

The script includes steady-state power balance, maximum-capacity operation, monotonic sensitivity guards, and backward-Euler energy conservation and time-step refinement checks. Values in the JSON's case outputs are degrees Celsius except fields with the `_W` suffix.

## Topology and assumptions

- Two decks of three E1.S modules each: 6 mm envelope per drive, NAND nominally lidward. Upper deck has no extra copper slab and uses the 0.2 mm nominal contact allowance to the 3 mm lid. Lower NAND deck feeds the 2 mm middle spreader and then the lid via side links. CPU feeds the separate 2 mm shared spreader and then the lid. Capacitance and contact areas are not measured; nominally facing capacitors are given no direct load-bearing contact or cooling credit.
- PCB heat may flow across the 1 mm rear copper and PET insulation arrangement toward the 19 mm, eight-cell bay. A separate low-conductance break and PCB-to-cold-lid link are hypothesized alternatives, not a validated drawing. The exposed battery-side metal face on the inverted host and perimeter can reject limited passive heat. Delivered power electronics losses are lumped in PCB. Pack heat is a chosen study load, not a P28A prediction.
- Heat loads at maximum-source scenario are CPU 50 W + six SSDs × 25 W ([Solidigm maximum average active read/write spec](https://www.solidigm.com/content/dam/solidigm/en/site/products/data-center/product-briefs/e1-s-product-brief/d7-ps1010-e1-s-product-brief.pdf)) + board 20 W + battery 2 W = 222 W, not a verified 240 W electrical power closure. The boundary uses a cold plate held nominally at 28 °C with 240 W capacity and effective 22 W/K lid-to-plate conductance (including actual contact/spreading to be measured). Ambient 35 °C at 55% RH dew point is ~24.61 °C; 75% RH shifts it to ~29.90 °C and the model raises the cold plate setpoint accordingly.
- Nominal effective conductance per upper and lower SSD is 3 W/K, CPU-package interface 5 W/K, CPU lateral links 4 W/K combined, mid-spreader lateral links 6 W/K combined. Remaining paths are explicit in the Python file; these are scenario parameters, not verified material/contact properties. Edge spreading, TIM compression, assembly variation, pressure, warpage and battery temperatures are not spatially resolved.
- The dock is a boundary condition only. No proof is made that the compressor, condenser or shroud reaches an indicated capacity, nor that all exposed cold points meet the dew-point margin.

## Results from actual run (engineering scenarios)

| Scenario | Lid °C | CPU node °C | Lower SSD °C | Upper SSD °C | Battery avg node °C | Cold plate heat W |
|---|---:|---:|---:|---:|---:|---:|
| Nominal inputs | 37.7 | 62.9 | 58.7 | 46.1 | 61.8 | 213.8 |
| Humid 75% RH | 42.6 | 67.6 | 63.4 | 50.9 | 64.5 | 212.5 |
| CPU side links 4 → 2 W/K | 37.6 | 75.5 | 58.7 | 46.0 | 66.0 | 212.2 |
| Middle side links 6 → 3 W/K | 37.7 | 63.1 | 70.6 | 46.0 | 63.0 | 213.1 |
| Upper contact 3 → 1.5 W/K per SSD | 37.7 | 62.9 | 58.7 | 54.4 | 61.8 | 213.8 |
| Lid-to-cold-plate contact 22 → 11 W/K | 47.2 | 72.0 | 68.0 | 55.5 | 67.1 | 211.2 |
| Proposed PCB lid path + stronger battery isolation | 37.9 | 60.3 | 58.6 | 46.2 | 49.3 | 217.2 |
| Above + independent battery air path 0.30 W/K | 37.8 | 60.2 | 58.5 | 46.2 | 42.4 | 216.0 |

The 180 W capacity clamp under 222 W source load leaves no plausible steady full-load operation: the linear network finds a balance only by raising enclosure temperatures far beyond model validity; those JSON values must not be used as physical predictions. With no dock heat removal after nominal steady state, CPU proxy rises to 84.5 °C at 60 s if full load continues, versus 56.8 °C if the firmware could instantly bring CPU/SSD/board loads down to 10/9/10 W. The latter is a sensitivity, not a safe delay recommendation. Include an independent fault signal, power limiting, and shutdown recovery.

## Battery redesign sizing

Use 45 °C as an internal *screening* target for the battery-average node at 35 °C intake, not a pack charging specification or absolute safe cell limit. The candidate thermal break lowers assumed backside-to-battery leakage from 0.25 → 0.05 W/K and routes the PCB heat to the cold lid through a separate 0.8 W/K link. Remaining battery heat uses an independent path to unheated intake air, potentially from its exposed outer face to fins; the stated W/K is effective end-to-air conductance including every interface, not a gel material value.

| Assumed pack self-heating | Additional ambient-path minimum without redesign | With PCB reroute and battery break |
|---|---:|---:|
| 2 W | 0.68 W/K | 0.14 W/K |
| 5 W | 0.98 W/K | 0.44 W/K |
| 10 W | 1.48 W/K | 0.94 W/K |

At the assumed 2 W load, specifying 0.30 W/K instead of the mathematical 0.14 W/K floor produces about 42.4 °C at the battery-average node, but is not enough to guarantee 45 °C at 5 or 10 W or the hottest cell. Prefer the 35 °C intake path over using the refrigeration plate as the battery sink. The [Molicel P28A cell datasheet](https://www.molicel.com/wp-content/uploads/INR18650P28A_1.3_Product-Data-Sheet-of-INR-18650-P28A-80093.pdf) labels 0–60 °C as the *ambient* charging range, not the assembled pack’s right-to-charge limit; validate cell temperatures and set independent BMS charge/discharge cutoffs from cell and pack criteria.

## Next physical checks

1. Separate the PCB hot path from the battery bay. Test the two 2 mm spreader routes independently and measure temperature drops source-to-copper, copper-to-lid and lid-to-cold-plate under known dummy heat loads. Prioritize the PCB-side hotspot and the hottest individual cell, not an eight-cell average.
2. Instrument the CPU, all six drives, PCB power rail hotspots, cold lid center/corners, and battery bay; record ambient and internal RH. Repeat at full PD output and at elevated humidity. Check actual TIM compression, electrical insulation, fit and exposed cold points.
3. Measure cold-side heat and dock power during autonomous fault tests at reduced bench-safe loads. Confirm that poor cold plate contact, compressor trip and over-dew-point/high humidity conditions are visible to the host and properly derate it. Replace assumed parameters with measured thermal impedances before CFD, final part choices, or safety claims.
