# Storage Mini · 六盘存储主机

当前基线：**Core Ultra 9 386H、板载 96 GB LPDDR5X 目标、单主板直连六块 E1.S、不装 PEX88096**。CPU 封装功率目标上限 50 W，外壳 127 × 127 × 50.8 mm，侧壁和顶底厚 3 mm，G4 圆角不变。

- [双均热板、实心铜填充与底座接触](engineering/PD6-DUAL-VAPOR-CHAMBERS.md)：CPU 上方和两层 SSD 之间各一块 2 mm 密封均热板，上排盘保留侧向插拔空间。
- [八节电池结构](engineering/PD6-DOCK-MOUNT.md)：19 mm 电池舱，8×18650 和四角保护板占位；电池侧 1 mm 铜背板和绝缘不接冷板。
- [48 V EPR 供电和电池路径](engineering/PD6-EPR-240W-QUALIFICATION.md)：48 V / 5 A 额定输入，240 W 是供电能力，不是常态发热；[入口保护子图](engineering/epr_front/PD6-EPR-48V-EFUSE.md)。20 V 输入是旧备选。
- [独立制冷供电底座](engineering/DOCK-RIGHT-SERVICE.md)：200 × 200 × 100 mm、底进右出、右面双按钮和 AC/PD 接口、其余三个立面封闭；[200 W 冷量敏感性](engineering/PD6-VC-200W.md)。
- [主板平台与直连盘位的校核边界](engineering/PTL386H.md)：目标配置，不代表已验证全部根端口或已完成板载内存训练。

复算现行机械包络（CadQuery 2.7）：

```sh
cd engineering
python pd6_dock_mount.py --with-vapor-chambers --out /tmp/storage-mini
```

原脚本、文件名及内部工程代号保留，避免破坏复算和可追溯性。**当前不是制造发布版**：整板布局和布线、精确厂商资料、线束/接口、热测及电气安全台架待完成。
