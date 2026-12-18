# Storage Mini · 整机装配

- [主机正放 STEP](cad/assemblies/storage-mini-upright.stp)
- [硬盘朝下 STEP](cad/assemblies/storage-mini-ssd-down.stp)
- [SHA-256 校验](reports/SHA256SUMS)

两份均为机械校核装配，各 50 个实体，按壳体、主板、散热、SSD、母座预留、电池和主板器件分七组。[SSD 双面结构与主板细化状态](INTERIOR-DETAIL.md)。装配树里可单独选中壳体和 SSD 盖板。后置 USB-C 母座为待定接口；[E1.S 母座到主板的连接](E1S-CONNECTION.md)：下排直焊，上排一块小板和软排线；相关板位和通道见独立的空间 STEP。实际配合仍待核对。

- [壳体 STEP](../mac-mini-studio-house/cad/storage-mini-housing-body.stp) · [SSD 侧盖板 STEP](../mac-mini-studio-house/cad/storage-mini-ssd-cover.stp)
- 侧壁、底面和独立 SSD 盖板统一为 2 mm。SSD 顶板沿 G4 外轮廓向内缩 2 mm，名义 123 × 123 × 2 mm。壳体四边伸到顶面，与顶板齐平，无台阶。[顶板几何校核](reports/inset-cover-check.json)。SSD 模组上移 1 mm、电池模组下移 1 mm，主板上下各多 1 mm。上层铜件与平盖恢复名义接触；CPU 上方的导热连接、盘线束与盖板锁固待验证。[堆叠与几何校核](reports/motherboard-headroom-check.json)

当前基线：**Core Ultra 9 386H、板载 96 GB LPDDR5X 目标、单主板直连六块 E1.S**。[整机基线](../SYSTEM-DESIGN.md)以 30 W 为持续封装功耗目标、以 50 W 作工程验证，外壳 127 × 127 × 50.8 mm，侧壁和顶底厚 2 mm，G4 圆角不变。

- [双均热板、实心铜填充与底座接触](PD6-DUAL-VAPOR-CHAMBERS.md)：CPU 上方和两层 SSD 之间各一块 2 mm 密封均热板，上排盘保留侧向插拔空间。
- [八节电池结构](PD6-DOCK-MOUNT.md)：19 mm 电池舱，8×磷酸铁锂 18650 和四角保护板占位；电池侧 1 mm 铜背板和绝缘不接冷板。
- [48 V EPR 供电和电池路径](../mainboard/PD6-EPR-240W-QUALIFICATION.md)：48 V / 5 A 额定输入，240 W 是供电能力，不是常态发热；[入口保护子图](../mainboard/epr_front/PD6-EPR-48V-EFUSE.md)。
- [独立制冷供电底座](../cooling-dock/DOCK-RIGHT-SERVICE.md)：200 × 200 × 100 mm、底进右出、右面双按钮和 AC/PD 接口、其余三个立面封闭；[200 W 冷量敏感性](../cooling-dock/PD6-VC-200W.md)。
- [主板平台与直连盘位的校核边界](../mainboard/PTL386H.md)：目标配置，不代表已验证全部根端口或已完成板载内存训练。

[中间均热板与层间铜块一体 STEP](cad/parts/storage-mini-middle-vapor-chamber-copper.stp) · [含双面器件的 SSD 参考 STEP](cad/parts/micron-7450-e1s-mechanical-reference.stp)。

复算本次电池支架更新（CadQuery 2.7）。先从 [原基线 4f7921b](https://github.com/isarmg/storage-mini/tree/4f7921b6273e2e08e4188eb3248a494cccb264a5/host-assembly/cad/assemblies) 取得原正放及硬盘朝下两个同名 STEP，放在同一目录；脚本比对原字节后输出新版支架、装壳验配和两份整机：

```sh
cd host-assembly/source
python update_battery_holder_assembly.py --baseline-dir /path/to/4f7921b-hosts --out /tmp/storage-mini-new
```

原基线生成顺序（中间预设仅用于旧装配流程，不等同于现行托架）：

```sh
cd host-assembly/source
python pd6_dock_mount.py --out /tmp/storage-mini-baseline
python ssd_cover.py /tmp/storage-mini-baseline/Storage-Mini-host.upright.study.step --out /tmp/storage-mini-body
python interior_detail.py /tmp/storage-mini-body/storage-mini-upright.stp --out /tmp/storage-mini-interior
python battery_cradle_contour.py --out /tmp/storage-mini-holder
python flat_housing.py /tmp/storage-mini-interior/storage-mini-upright.stp /tmp/storage-mini-holder/storage-mini-battery-holder-fit.stp --out /tmp/storage-mini-flat
python motherboard_headroom.py /tmp/storage-mini-flat/storage-mini-upright.stp --out /tmp/storage-mini-restacked
python inset_cover.py /tmp/storage-mini-restacked/storage-mini-upright.stp /tmp/storage-mini-restacked/storage-mini-battery-holder-fit.stp --out /tmp/storage-mini-inset
python detail_storage_stack.py /tmp/storage-mini-inset/storage-mini-upright.stp --out /tmp/storage-mini-detail
python group_host_assembly.py /tmp/storage-mini-detail --out /tmp/storage-mini
```

只保留现行主机与制冷底座；内部工程代号保留以兼容已复算的生成和 KiCad 文件。**当前不是制造发布版**：整板布局和布线、精确厂商资料、线束/接口、热测及电气安全台架待完成。

- [双侧连续弧托与验配 STEP](BATTERY-CONTOUR-CRADLE.md)：8 节 18650，每节下架左、右各一条弧托，60.2 mm 连续承托；背托接到侧壁与前后端壁，四角保护板共架。
