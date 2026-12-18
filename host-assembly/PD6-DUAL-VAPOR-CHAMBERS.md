# Two separate 2 mm sealed vapor chambers: PD6 thermal-stack study

本页主体为固定旧版的双均热板结构研究；其中 3 mm 外壳、支架、层叠位置和整机干涉数值不是现行机械结果。[现行整机 STEP](README.md)使用 2 mm 外壳。现行无台阶 2 mm 平盖与上移 1 mm 后的上层铜件名义接触；下文的温度数据不等同于实测接触热阻。CPU 上方净高增加 1 mm，导热连接不在本次几何验收范围内。

The study configuration substitutes two full layer parts, not heat pipes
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

For the original fit study, see the [pinned model-generation source](https://github.com/isarmg/storage-mini/blob/436685b16140cd2a5233afe9f16dba9884d6f45e/host-assembly/source/pd6_dock_mount.py) and [pinned readback report](https://github.com/isarmg/storage-mini/blob/436685b16140cd2a5233afe9f16dba9884d6f45e/host-assembly/reports/pd6-dual-vapor-chambers.json). Its output is a study envelope, not the current host or a commercial chamber construction.

The space above the middle vapor chamber around the upper E1.S is occupied
by two solid copper infills of 6.2 mm nominal height (Z41.6–47.8). All three
lateral insertion lanes are joined into a service corridor, leaving upper
SSD bodies, side sockets and nominal side clearance open rather than trapping
the cards or creating fragile sub-mm copper webs. Geometry asserts that
both infills reach the cold lid and middle chamber at nonzero face area.
Actual interface material, loading, flatness and retention remain open.

## 研究版整机回读

旧研究版的两份 STEP 各 51 个实体，记录了当时双均热板与配合包络的几何。旧模型两个后置 USB‑C 候选包络各与旧上半支架相交 18.534 mm³（Z20.9–23.8 mm）；旧 CPU 量规至第一块均热板名义间距 3.534 mm。两项均见[固定版本报告](https://github.com/isarmg/storage-mini/blob/436685b16140cd2a5233afe9f16dba9884d6f45e/host-assembly/reports/pd6-dual-vapor-chambers.json)，不转用到现行支架或整机。

[现行电芯与保护板支架](BATTERY-CONTOUR-CRADLE.md)与[现行整机](README.md)分别提供更新后的机械文件。导热件压紧、热阻和温升须用实际硬件验证；未定型 USB‑C 插座不在实体 STEP 内，实体尺寸及插拔仍须另验。
