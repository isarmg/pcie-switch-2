# PD6 Core Ultra 7 265H LPDDR5X memory candidate

This is an evidence-backed net intention, not CAD wiring, qualified MRC, or production release.

- Intel's [842704-002 Chapter 18](https://cdrdv2-public.intel.com/842704/842704-002.pdf#page=154) x32 POR table lists 128 Gb/315-ball ODP, 2R, full 8×16 subchannels / 64 GB. Use four packages (128 bits/64 GiB); two yield only 64 bits/32 GiB, not the indicated full POR. Half-population boot support is not established. Intel lists 7467 Type 3 and 8400 Type 4; no PCB layout certification follows from these rates.
- [Micron Y52P production data sheet rev H](https://4donline.ihs.com/images/VipMasterIC/IC/MICT/MICT-S-A0029152652/MICT-S-A0029152652-1.pdf?hkey=6D3A4C79FDBF58556ACFDE234799DDF0#page=21): Table 1 confirms exact MT62F4G32D8DV-023 AIT:C, 16 GiB and 8533 Mb/s device rating; Fig.7 defines 8×x8 dies /2 channels /2 ranks; Fig.8 authoritative top-view 315-ball grid; Fig.10 defines 12.4×15 mm typical, 1.3 mm max and package drawing. Logical grid alone isn't pad geometry. DMI normalized to Table 9 notation.
- Four-pack mechanical candidate adds centers (-13,16) and (3,16) mm next to (-46.5,-8.5) and (-29,16), without changing CAD here. U_MEM1–4 are logical indices only, not fixed mapping to physical U2/U3/U7/U8. Align package assignment/orientation to CPU pad clusters after confirming CAD axis conventions, pin escape, routing and MRC channel mapping. Mechanical non-overlap does not guarantee routability.

## What the CSV establishes

248 candidate DQ/RDQS/CK/CA/CS logical endpoints, 31 per x16. Uses no-swizzle assignment and the Intel ascending alias. Tests verify the alternate alias against all 72 CA/CS positions described by Intel §18.1.10 Table 61. One CK pair/channel, RDQS pair/byte, two active-high CS pins per channel. Exact memory training and firmware pin/channel assignment still open.

16 CPU WCK outputs versus 32 Micron WCK inputs, and 16 Micron DMI I/Os without explicit CPU host DMI balls. **Do not assume WCK branch connections or DMI NC/termination.** Obtain authorized Intel PDG/reference routing and MRC policy for WCK fanout and DMI/DM/DBI/ECC handling. RESET G59→H1 intent is recorded; level, timing and sequence remain open.

Per-device Micron H15 ZQ_A uses separate 240 Ω ±1% to VDDQ (Table 9), distinct from Intel AB44 DDR_RCOMP. Device rails: nominal 1.8 V VDD1, 1.05 V VDD2H, either VDD2H or 0.90 V VDD2L, 0.50 V VDDQ for 8400; 0.45 V option applies only ≤7500 per Micron; 0.30 V applies in ODT-off mode only. These are ball rail classes, not VRM or host rail prescriptions.

Intel electrical workbook SHA e09485dba4f1402ccd01782688fa3c5a3bcc35218f06c99ba31eb6efe9f5d164. LPDDR5_DC_Specification records 30 Ω minimum DQ driver/ODT in cited entries and board 1% compensation resistors to VSS in note 8 (99 Ω minimum in SM_RCOMP rows). Confirm AB44 implementation in platform-specific guide. AC Specifications rows 23–39 stop at 6400 MT/s and are preliminary; do not extrapolate to 7467 or 8400 or interpret generic timing labels as a WCK layout design guide. Authorized PDG/IBIS and measured SI/PI/boot margins are still required.

## Reproduce

Download Intel PDF above and use pdfdetach -saveall intel842704.pdf. Install openpyxl. Run:

    python audit_lpddr.py 842704-001_Ballout.xlsx --out out
    INTEL_BALL_XLSX=842704-001_Ballout.xlsx python -m unittest -v test_audit_lpddr.py

CSV 1260 package balls is not 1260 wired nets: 892 power/GND classifications, 64 NC/RFU, 48 WCK/DMI blocked, 4 pending reset, 4 passive ZQ and 248 candidate connections.
