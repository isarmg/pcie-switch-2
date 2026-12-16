# Storage Mini 主机装配

现行装配由 [双均热板与上层铜填充](PD6-DUAL-VAPOR-CHAMBERS.md) 定义。从 SSD 面将 127 × 127 × 50.8 mm 主机放在冷板上。导出 STEP 由 `python pd6_dock_mount.py --out /tmp/storage-mini` 生成，包含六块 E1.S 占位、两块 2 mm 均热板、八节 18650、14 个电池定位肋和四角保护板占位。电池层为 19 mm，电池侧保留主板背面 1 mm 铜板和双面麦拉；CPU 及 SSD 通过冷盖而不是电池层散热。模型不代替电芯固定、泄压、USB 母座、线束及公差验证。
