# PD6 host: 2-inch eight-cell cold-dock configuration

127 × 127 × 50.8 mm; original G4 rounded profile; 3 mm enclosure.
The export is physically inverted from the normal service drawing so the
SSD lid is the downward-facing cold-dock contact surface. The side mounting
structure of the independent dock must carry host load, not the evaporator.

| Original service orientation, bottom to SSD lid | mm |
|---|---:|
| enclosure bottom / lower structure allowance | 3 / 2 |
| eight cylindrical cells | 19 |
| board-side sheet stack (PET / Cu / PET) | 0.1 / 1 / 0.1 |
| PCB / upper CPU, TIM and component envelope | 1.6 / 4.8 |
| shared CPU copper / lower E1.S | 2 / 6 |
| inter-SSD copper / upper E1.S | 2 / 6 |
| top dielectric/TIM / enclosure lid | 0.2 / 3 |
| total | 50.8 |

The 2 mm saved versus the previous published stack is reserved, nominally:
+1 mm for lower structure and +1 mm for the envelope above the PCB. This
keeps the PCB and rear USB-C aperture datums unchanged. No top copper plate.
Two E1.S layers are loaded with populated/hot faces toward the lid, subject
to verifying actual bare-board parts. Middle and shared copper upper faces
must reserve capacitor pockets. No unverified capacitor grooves are cut.
110 × 110 mm colder-face contact is a target area, not an approved enclosure load area.
CPU and deeper SSD-to-lid thermal bridges must bypass the cell tier and still
clear the SSD insertion and high-speed connectors.

The center six cells are X-axis, the two flanks are B6/B7 on the Y axis, and
the four corner board blocks are envelopes only. Five 0.25 mm inter-cell
barriers and 14 valley-rib blanks are modelled. The ribs use 0.25 mm radial
nominal cell relief on the CAD dummy (not an interference fit). Ribs did not
consume the 0.4 mm vertical cell clearance. End retention, vibration,
terminal insulation, fuse/BMS, independent cold-side gel windows, wire
routing and vent space are not qualified. Sample-cell geometry is Molicel P28A
max 18.6 × 65.2 mm, approximately 80.8 Wh summed nameplate typical energy.
Qualification, electrical architecture and USB-C parts remain open.

Reproduce:
`python pd6_dock_mount.py --out /tmp/pd6-dock`
(CadQuery 2.7 used). Geometry and STEP reopen checks are in that generator.
Do not use the study as manufacturing drawings.

## Optional conductive-web geometry

Run the same generator with `--with-bridges` for the two front/rear copper
webs, each 40 × 5.5 mm in plan and 17.2 mm tall. They connect the shared CPU
plate and middle SSD plate to the cold lid without crossing the six drive or
socket envelopes. An ideal parallel 1D copper-only estimate is 9.98 W/K;
pockets, spreading, lid/TIM interfaces and manufacturing bond resistance are
not included. This does not implement the additional PCB-to-cold-lid pickup
or independent battery-to-air path from the thermal network.
