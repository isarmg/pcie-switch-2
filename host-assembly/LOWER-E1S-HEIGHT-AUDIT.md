# Lower E1.S direct-SMT card-height screen

Pinned input: [upright STEP at `fc38fc7b`](https://github.com/isarmg/storage-mini/blob/fc38fc7b4ad221212e1f0294f0454d18161b8ac6/host-assembly/cad/assemblies/storage-mini-upright.stp). Obtain that exact file; [current main](README.md) has a revised battery assembly and is not accepted by this replay. Git blob b52573eaeb8331955cb6b234c9c0e20809581399. SHA-256 efbc57bf3942103e244f1e5d2ff31ab3f9f253d1447ddeea52dcd91ec09ea05d. Run `python host-assembly/source/lower_height_audit.py /path/to/storage-mini-upright.stp --sweep` with CadQuery. Geometry and screening only, not a part approval.

## Official drawing cross-check

| Candidate | Actual card-center datum above SMT host PCB | Different dimension not usable as card center |
| --- | ---: | --- |
| [TE 2327672-1, customer drawing D5, sh. 1](https://www.te.com/commerce/DocumentDelivery/DDEController?Action=srchrtrv&DocFormat=pdf&DocLang=English&DocNm=2327672&DocType=Customer+Drawing&PartCntxt=2327672-1) | (3.05) mm REF | (5.35) mm housing |
| [Molex 2069230056, manufacturer A3 sales drawing, sh. 1 on Mouser](https://lv.mouser.com/datasheet/2/276/2069230056_sd-1830374.pdf#page=1) | (3.05) mm REF, extracted from front-view drawing dimensions; tolerance not specified by REF | 5.55 mm max housing |
| [JPC DRWC-014821, sh. 1](https://www.jpcco.com/storage/uploads/1795506874_PDAU51056XR10X-0_EDSFF%201C%20Right%20Angle%20Connector%202D.pdf) | Dim B 3.05 or 4.05 mm; 4.05 options PR102-0/no metal key, PR104-0/metal key | 5.55/6.55 mm housing |
| [Amphenol ME1005610211081, drawing sh. 1, C–C](https://cdn.amphenol-cs.com/media/wysiwyg/files/drawing/cme100561021108x.pdf) | (4.26 + 5.83)/2 = 5.045 mm nominal | 7.05 mm body; Gen4 listing not Gen5 qualification |
| [Amphenol Gen6 family sh. 3](https://cdn.amphenol-cs.com/media/wysiwyg/files/documentation/datasheet/ssio/ssio_pcie_gen6_mini_cooledge_060_cardedge.pdf#page=3) | Right-angle 4.05 mm; 7.805 mm is a two-piece orthogonal variant, not a qualifying single right-angle part | Do not substitute chart height for mounting topology |

No current manufacturer offering was verified as both a fitting high-stack single direct SMT connector and an electrically qualified E1.S socket. No evidence for sourcing lead time or manufacturer commitment for the proposed custom part.

## Geometry and assumptions

PCB top Z26.8, current packaged placeholders peak Z28.400 (CPU 28.066), existing lower 2 mm VC Z32.60–34.60. Pinned-study lower units Z34.715–40.485 and card center Z37.6. Fixed middle VC planar lower face at Z40.60; its side rail projections start lower but are outside the pinned drive lanes. 6 mm symmetric envelope for alternate SSD is an assumption, not evidence of product tolerance.

A proposed relocated lower VC plane with worst-case residual 0.20: H >= (28.40−26.80)+3.00+.35+2.00+.60+.20 = 7.75 mm. Nominal interface .35 = .15 remaining combined clearance/TIM and .20 local budget; additional .60 arithmetic tolerance .10 connector siting + .10 VC flatness + .10 PCB + .15 occupied component + .15 mating/load displacement. Numbers are engineering allowances, not controlled manufacturing data. No thinning/milling the sealed VC. Do not combine the assumed stack with real sign-off without replacing these numbers.

| Candidate architecture | Actual CAD screening | Separate blocker |
| --- | --- | --- |
| Existing card center 10.80 | Current VC and drive positions, physical upper and lower thermal nominal .115 mm in 5.77 mm model; no card displacement | Custom single-piece board-direct connector + dimensioned terminal drawing + source commitment; no present qualified part |
| 8.80 quote target | Lower 2 mm VC Z30.25–32.25, package worst 1.25 mm for provisional placeholders; dry lower drive Z32.715–38.485; 2.115 mm specimen top gap to fixed VC | Separate solid conductive saddle bridging ≈2.115 mm plus compliant thin TIM; no thick soft pad; custom connector still needed |
| 7.80 contracted target | Lower 2 mm VC Z29.25–31.25, package worst .25 mm provisional; dry lower drive Z31.715–37.485; 3.115 mm specimen top gap | Most sensitive to real component heights; requires ≈3.115 mm thermal saddle and validated load restraint; custom connector still needed |
| Highest applicable catalog 5.045 | Simulated VC intersects modeled CPU 1582.5 mm³ and memory devices >1100 mm³ combined | Fails unchanged 2 mm lower chamber + PCB-component geometry, irrespective of nominal SSD fitting alone |

## Independent gates before choosing or building

1. Tolerance/thermal contact: get the actual signed drive case interface and real assembled tallest motherboard envelope, obtain manufacturer 2mm sealed VC keepout/clamp pressure and thickness/flatness data, and re-run worst-case CAD. In the lowered cases size a solid dry-face thermal saddle with controlled thin TIM, spring load and fastener load applied through chassis into supporting hard stops—not the SSD or SMT socket. Then run max-power thermal/contact/flatness bench A/B comparing lower and fixed middle thermal paths. The host shell and upper FPC geometry remain unchanged in the screen.
2. Electrical: obtain custom vendor drawing with E1.S 1C pin mapping, mating card envelope, standoff/coplanarity and nominal tolerance, actual paste/PCB footprint and anchors; confirm rate with S-parameters/eye and 12V power/current/inrush so the mechanically tall solution does not imply electrically qualified.
3. Assembly/load: obtain actual socket maker wipe, seat travel and force, then rerun continuous CAD sweep and mechanical test with separate guidance mating stop. Isolated dry-slide samples at H7.80, H8.80 and baseline H10.80 have identical volumes toward −X (0 and −1 all clear; −2 outer shell intersections .261 mm³ each; −3 outer 4.346 each; −4 all 21.051/5.440/21.051 mm³) show an existing path issue, not introduced by lowering; it invalidates a presumption of in-shell assembly. These are fixed-axis translations at discrete offsets, not a continuous clearance certification or a test of a lid-open path. Evaluate pre-mating at lid-open with alternative guide or apposite local guide relief only if the measured path requires it. No moving CPU/RAM pads, adding lower interposer or touching upper FPC.
4. Physical sample hold: no actual vendor connector CAD and pressure/electrical data, so no release-ready label and no production STEP.

## Local envelope for a reversible comparison

Actual intersection bounding boxes below are baseline-model coordinates in mm. X negative points away from the direct socket, Z is 36.815–38.385 at H10.8 (subtract 2 or 3 mm at H8.8 or H7.8). The solids only intersect the thin PCB outline at these stations, not the full 6 mm drive body. These ranges bound observed overlap, not a machining outline or nominal travel spec.

| Conditional rollback | Negative-X obstruction |
| --- | --- |
| 2 mm | Two inner corner arcs, x −59.610 to −59.2509, absolute y 47.1048–48.05 |
| 3 mm | Two inner corner arcs, x −60.610 to −59.2509, absolute y 43.4504–48.05 |
| 4 mm | Outer lanes x −61.610 to −59.2509, absolute y 16.55–48.05; center now meets flat x −61.610 to −61.500, y −15.75 to +15.75 |

Obtain the vendor mating travel first. At up to 3 mm, a removable/redesigned local guide or separately reviewed local relief can be compared at two corner arcs; at 4 mm, compare lid-open or pre-mated assembly first because the original side-wall conflict spans all three bays. Neither accepts a reduced shell wall, reduced screw engagement or a thinner chamber without a separate manufacturability review.

The bboxes can be reproduced in the CadQuery script's context by intersecting shell `s[0]` with each baseline lower SSD `s[i].translate((dx,0,0))` for `i in (11,12,13)`; run `q.BoundingBox()` for each solid in the result.
