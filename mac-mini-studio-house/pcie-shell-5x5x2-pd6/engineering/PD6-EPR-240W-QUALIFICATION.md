# Active power architecture: 48 V EPR with notebook battery path

Supersedes the 20 V / 5 A adapter study as the active host design. The
48 V / 5 A / 240 W rating is the electrical port capability, not a
target load or heat input; dock refrigeration ceiling is 200 W.

## Power path

- Certified-candidate receptacle/cable and independently implemented EPR
  CC protection, source/cable identification, back-to-back gated input
  isolation and input monitoring. No application power until the sink
  controller confirms the actual contract and the port is safe. A valid
  20 V SPR fallback may be supported with its own contracted limit; a
  failed EPR exchange is not authorization to reuse stale limits.
- 48 V to regulated nominal 20 V SYS via a dedicated buck power stage,
  then separate regulated CPU/SSD/aux rails. Separate monitored 4S2P
  battery charger/boost stage and BMS; charge/assist mutually exclusive.
  Pack layer remains cells and protection only. Control against the
  contracted current, cable capability and temperature. Battery cannot
  drive VBUS. Discharge uses supervisory hardware enable, not just the OS.
- TPS26750A with TPD4S480 is the EPR front-end evaluation baseline. TI
  PMP41115 establishes a reference for charging and protections, NOT an
  integrated dual-source SYS load-sharing solution. A separate battery
  stage controls boost into SYS with verified current sharing. BQ24800 has
  max recommended VBUS 24 V and is **not** a directly connected 48 V
  controller. No production topology implementation is represented by the
  numbers below.
- Power inlet preserves D+/D− as USB data. They are not strap pins or
  power button wires. Verify simultaneous data/PD role and direction;
  standalone dock does not have a data device unless implemented.

## Internal design margins and qualification

Port remains rated 240 W; **225 W continuous policy** and 4.8 A internal
nominal guard are engineering targets. Validate current measurement
tolerance; the programmed max plus worst-case tolerance must not exceed
5 A or the actual negotiated limit. Real input voltage examples 45.6,
48 and 50.4 V are power stress points, not a transcription of USB-IF VBUS
acceptance thresholds. Do not advertise internal policy targets as CTS
pass criteria or use the activity model instead of test instruments.

At 48 V and assumed 94% 48-to-SYS efficiency, 225 W policy supplies
211.5 W to SYS. With 200 W SYS demand, the modeled charge allowance is
about 8 W after a 3 W guard and 94% charger efficiency; at 120 W SYS it
permits the nominal 80 W charge cap if battery safety permits. In the
deliberately pessimistic low-voltage/90% case, about 197 W is available
to SYS without battery. Battery can supplement about 3 W of SYS to keep
200 W, or the system derates if BMS denies it. Battery-only transfer
requests a 100 W ceiling; test stopping background SSD tasks and handling
unsafe source loss. SYS ceiling and charge share are not warranties.

**Required baseline:** test USB-IF EPR/SPR, cable identity incl. 3 A/5 A
and invalid cable, attach/detach, rejected contracts, reset, inrush,
VBUS discharge, OVP/OTP/OCP and sink fault backfeed on an approved EPR
analyzer. Check connector/cable temperatures and the power stage's
thermal headroom at 35°C ambient and simultaneous refrigeration.
[USB-IF testing](https://usb.org/usbc);
[TI controller](https://www.ti.com/product/TPS26750A);
[TI reference design](https://www.ti.com/tool/PMP41115).

**Additional internal tests:** powered hot-plug and forced adapter loss at
storage load; probe the most remote E1.S 12 V node, SYS, battery current,
EPR VBUS and gate states; verify no storage reset/data loss and no exposed
source power. Measure fastest fault recovery without requiring software
scheduling. For scale, holding 200 W for 1 ms while SYS falls from
20 V to 17 V needs 3.6 mF even before ESR or tolerance; neither 17 V
nor 1 ms is a released electrical requirement. Independently fault the
BMS, weakest group and sensor; no charger/discharge simultaneous drive.
Measure the hottest cell during the 80 W charge test. Do not use nominal
D+/D− or EPR state as assurance of safe transfer. No hardware waveform,
certification or 240 W continuous load test yet.

## Dock-local controls and enclosure

One button controls dock itself; one button only starts PD6, and only
after a deliberate debounced press. No host button, no boot on cable
attachment/renegotiation, no direct unplug emulation. Send an explicitly
paired digital command to an always-on host controller; verify VDM
transport capability and role/firmware before committing to PCB routing.
PWRBTN# is a separate motherboard signal. Never translate unpaired RX or
mere PD EPR-ready into a pulse. A system that's already on remains on when
the host-start-only button is pressed. Dock stop should never abruptly
drop an operating host's PD connection. Actual transport authentication
and capability are **not implemented** by the policy harness.

Right wall is the only cut-out among the four vertical faces. Both buttons,
AC inlet, the PD output and discharge grille are all on the right; bottom
concealed intake remains. This supersedes the earlier drawing with rear
AC/PD and front buttons. The right service strip and wind outlets need
a new packaging check for clearance, airflow and mains isolation: do not
claim current CAD validates that panel.

Reproduce with `node pd6-epr-240w-policy.cjs > pd6-epr-240w-policy.json`.
13 power checks, 12 dock-button interlock checks and 13,440 crossed input
states passed; checks are algebraic and policy-only.
