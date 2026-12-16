# Dual vapor chamber host: 200 W refrigeration sensitivity

Reproduce with Node.js: `node pd6-vc-200w.cjs > pd6-vc-200w.json`.
Deterministic 24-run, nine-node steady-state network and embedded balance,
energy-routing, sensitivity, capacity-capping and bisection assertions. No
built package, CFD, measured thermal resistances or temperatures.

- Geometry follows PD6-DUAL-VAPOR-CHAMBERS.md: 2 mm CPU and 2 mm intermediate
  sealed chambers, solid upper infills, lower dry collectors. Loop is CPU →
  CPU VC → middle VC → upper infills → exposed SSD lid → dock plate; lower
  SSDs enter the middle VC and the upper SSDs enter at the lid. Individual
  SSDs are lumped by tier and not hot spots.
- 240 W is **PD electrical rating only**; never injected as heat. Normal
  illustrative allocation: 50 CPU + 6×22 SSD + 12 other DC W, 97% primary =
  200 W input, prior to charging. Simultaneous nameplate stress: 50 + 6×25 +
  15 DC W, 95% primary = 226.3 W input. The rest of each budget appears as
  PCB conversion heat only once. Assumed 0.25 W residual battery heat is not
  counted as PD draw in these no-charge cases.
- Dock sink cannot remove more than 200 W. At 35°C ambient setpoint equals
  max(28°C, dew point + 3°C) at 55% and 75% RH. This is a dry-use policy
  proposal, not a demonstrated condensation guarantee.
- Weak/nominal/strong conductances in sets quantify sensitivity, not
  equipment specifications. The three fixed-output profiles vary several
  coefficients together and do not form statistical confidence bounds.
  Battery path values assume a future independent route to ambient; none
  are claimed to be implemented. The extra heat paths to ambient are
  also placeholders, not a fan curve.
- Fast-charge rows stress 80 W *stored* plus 3 or 6 W pack dissipation,
  and 94% illustrative charger conversion. 80 W stored is a deliberate
  upper stress: the electrical pack-output limit for the proposed charger is
  80 W total, so these stress rows would instead be curtailed to
  77 or 74 W stored (or lower under voltage/current caps). Neither the stored
  energy nor the 240 W PD rating becomes heat. Charge acceptance and closest
  cell thermal cutoffs need the actual charger and BMS.
- CPU 85°C, SSD tier 70°C, PCB 80°C, representative battery 45°C are
  **illustrative screening thresholds**, not limits prescribed by the part
  makers or reliable hottest-cell temperatures. CPU PCIe and SSD power
  throttling must be implemented/bench validated; bisection just computes
  continuous power thresholds under the model.

At nominal contacts and 35°C, the 226.6 W thermal stress (including residual
battery heat) hits 200 W dock capacity, requiring 26.6 W other heat rejection
to reach steady state; that rejection occurs in the assumed network only at
unacceptable prototype screening temperatures. Holding CPU 50 W, six-drive
per-drive bounds in that stress case are 21.33 W at 55% RH and 17.95 W at 75%
RH. The cold-face setpoint rises from 28.0 to 32.90°C. These are initial
firmware trial targets, not guaranteed limits. Lower-drive-to-VC and
mid-VC-to-cold-lid contacts, independent battery cooling and droop
measurements are higher-priority than refining the nominal compressor number.

At assumed 80 W stored, 3 W internal fast-charge battery heating gives
43.55–44.03°C at nominal contacts; 6 W gives 49.07–49.55°C and fails the
45°C screen even when scaling CPU and drive heat to zero while holding the
charging stress and other heat constant. Battery-to-intake total conductance
for the 6 W row needs approximately 0.70–0.73 W/K vs assumed nominal 0.48,
or the pack must be derated. This number is end-to-intake, not TIM bulk
conductance and not a proposed BMS trip setting. Verify the hottest cell,
not pack average.
