# 100 × 46 mm 单排 12 槽 E1.S 主板

[KiCad 工程](E1S_12_100x46_Routed.kicad_pro) · [PCB](E1S_12_100x46_Routed.kicad_pcb) · [STEP](E1S_12_100x46.step) · [连通记录](ROUTING_STATUS.json) · [DRC](DRC.json) · [制造审查](FAB_STATUS.md)

**制造审查版，尚未达到制板和装配放行条件。**

- 板框范围为 X＝0 至 100 mm，Y＝−6 至 40 mm。12 个竖直 E1.S 保持单排，中心距 8 mm。按原硬盘外形，硬盘侧边到 Y＝40 mm 板边的名义距离为 7.25 mm。
- 两个竖直 USB‑C 的中心在 Y＝17 mm。从处理器面左边量，中点分别为 12 mm 和 24 mm。
- PEX88096 有一个 PCIe 4.0 ×4 上行和 12 个 ×4 下行。PCB 铜箔按实际焊球与连接器触点逐端核对。 [上行球位](UPSTREAM_X4.csv) · [下行球位](E1S_LANE_MAP.csv)
- 主工程已核对 258V 至雷电 4 口的各段差分铜箔及 USB 2.0 连接。另已核对两组 12 V 焊线入口、所有 12 槽保护供电、3.3 V AUX、连接器接地和 eFuse 控制。 [连通记录](ROUTING_STATUS.json)

主 PCB 已核对 14 对参考时钟、53 处时钟供电与接地连接，以及 12 槽的复位、在位检测和保护后 12 V 检测。KiCad DRC 报告 8 条几何警告和 499 项未连接。 [连通记录](ROUTING_STATUS.json) · [盘位边带电路](SLOT_SIDEBAND.md)

PEX88096 主供电和 258V 启动电路仍待完成，整板还需要验证叠层、阻抗与等长、持续载流和温升。参考时钟按 9ZXL1550D 数据手册核对封装和引脚。 [PEX 供电记录](PEX_SWITCH_POWER_FIT.md) · [258V 启动依据](HOST_BOOT_CIRCUIT.md) · [Renesas 9ZXL1550D 数据手册](https://www.renesas.com/en/document/dst/9zxl15x0d9zxl19x0d9zxl1951d-datasheet)

板级检查脚本使用 KiCad 的 Python。历史重建和导入脚本依赖本地保存的参考设计及旧基准。当前 KiCad 工程、封装和 STEP 可以直接打开。 [时钟连通依据](CLOCK_ROUTING.json)
