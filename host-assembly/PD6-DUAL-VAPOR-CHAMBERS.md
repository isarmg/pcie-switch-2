# Two separate 2 mm sealed vapor chambers, PD6 host candidate

现行无台阶 2 mm 平盖与上移 1 mm 后的上层铜件名义接触；下文的温度数据不等同于实测接触热阻。CPU 上方净高增加 1 mm，导热连接不在本次几何验收范围内。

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
`python pd6_dock_mount.py --out /tmp/pd6-vc`.
Output STEP is an external fit model, not the commercial chamber construction.

The space above the middle vapor chamber around the upper E1.S is occupied
by two solid copper infills of 6.2 mm nominal height (Z41.6–47.8). All three
lateral insertion lanes are joined into a service corridor, leaving upper
SSD bodies, side sockets and nominal side clearance open rather than trapping
the cards or creating fragile sub-mm copper webs. Geometry asserts that
both infills reach the cold lid and middle chamber at nonzero face area.
Actual interface material, loading, flatness and retention remain open.

## 整机装配核对

以同一套 G4 坐标将[电池和保护板支架](BATTERY-CONTOUR-CRADLE.md)放入整机，取代旧版零散支撑和矩形保护板占位。保留原外壳，两片支架、八节 18650 和四块保护板尺寸样件均进入整机；不改用户自定的固定方式。386H、四个内存和三个电源/接口器件的封装包络按当前主板装配高度放入。在未选定真实保护板和 USB-C 插座前，尺寸样件不能当作最终零件。

同一命令输出两个 STEP：`Storage-Mini-host.upright.study.step` 为维修正放视角，`Storage-Mini-host.study.step` 为 SSD 一侧向下、与制冷底座接触的视角。两者都从 STEP 重读验证，记录在 [装配检查](reports/pd6-dual-vapor-chambers.json)。

此项只检查几何。CPU 量规顶面到第一块均热板的距离是结构预算，尚无实物接触或热阻数据，不能当作导热垫厚度；压紧结构、CPU 热接触和温升还需验证。

后置 USB‑C 的壳体开口保留原位；插座为未定型预留包络，不进入实体 STEP。若报告中的 `rear_USB_C_battery_interference` 显示相交，不能据此批准插座：下一步以真实料号和装配图重验下缘，不能把相交视为已由外壳开孔解决。

本次两个端口各与上半支架相交 **18.534 mm³**，相交段为壳底基准 **Z20.9–23.8 mm**；未与八个电芯或保护板尺寸样件相交。CPU 封装顶面量规至均热板的名义距离为 **3.534 mm**。两份 STEP 各 51 个实体，原外壳和支架不改。
