# PD6：L1 槽端 12 V 欠压与 PERST0# 分图

**工程样板用原理图，不是可投板主板。** 接在现有 L1 eFuse 与 J3/B10 之间；从 J3 的 B1–B6 供电汇合区作 12 V 与回流的 Kelvin 采样，保留既有网名 `L1_12V`，不从 eFuse 芯片旁或源头取样。eFuse 的 `L1_PG_MON` 仍只用于遥测；其过压保护也仍独立负责上限。

- U2 采用 [TPS389001DSER](https://www.ti.com/lit/ds/symlink/tps3890.pdf)（SLVSD65A，DSE0006A 无裸露中心焊盘）。SENSE 用 8.66 kΩ / 1.00 kΩ，MR# 接本地合格 3.3 V，内部开漏 RESET# 用 10 kΩ 拉到同一电源。R21/R22 元件 0.1%，复算用总系数各 ±0.4%（含温漂与余量），按 ±1% 阈值、0.325%–0.825% 滞回、±100 nA 偏流。下落 **10.918–11.302 V**，上升 **10.954–11.395 V**；后一数值比 11.7 V 母线减去模型 0.22 V 输送压降还低约 85 mV。若新线束或预释放浪涌超此假设，重新校核，不能取此差值作实测。
- 两个 100 nF C0G 并联，选型基准为 [Murata GCM31C5C2A104JE02](https://www.murata.com/-/media/webrenewal/tool/library/common-pdf/static-model/component-list-s-mlcc-2608.ashx?cvid=20261106010000000000&la=en#page=40) 家族的 1206、100 V、±5%。用有效固装范围 180–220 nF、充电电流 0.90–1.35 µA、阈值 1.17–1.29 V，另给合计漏电 ±20 nA 预算。CT **约 154–323 ms**，名义约 214 ms，最短充电估值较 [SFF-TA-1009 4.1a 表6‑3](https://members.snia.org/document/dl/26837#page=30) 的 100 ms 多约 54 ms。数据手册没有保证所有短脉冲都使 CT 完整放空；有残压的短跌落、启动边界和复位脉宽必须用真实波形验，不能把这个估算直接外推。
- U3 用 [SN74LVC1G97DBVR](https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf) 图7‑4 的施密特 AND 接法（1、2 接地，3/6 为外部两路，4 输出，5 供电），因此开漏慢沿不直接喂普通 CMOS 输入，也不把弱上拉直接接盘。只有定时已完且主板 `L1_HOST_READY` 为高才释放复位；其上游必须确保参考时钟、平台条件，以及启用 PWRDIS 时表6‑3 的 100 ms 去使能等待均满足。板端未接时 R24 使 host 条件默认低；J3 单端输出用 22 Ω 串阻，卡端 4.7 kΩ 下拉。不能再让 SoC 的推挽输出直接并联驱动 J3/B10。
- 合格 `L1_RST3V3` 明确为 3.135–3.465 V，且应先于 eFuse 放行并维持到盘侧 12 V 已回落。用 SNIA 表6‑4 的 ±100 µA 负载、逻辑器件规定负载能力核算，带电静态约束为 VOH ≥2.381 V、VOL ≤0.453 V。VDD **确实为 0 V** 时，用驱动器 `Ioff` 10 µA 和卡输入预算核算下拉静态 ≤0.523 V；这不能代替对 0–正常供电之间的动态检查。仍需顶层实现 `L1_EN_UVLO` 的默认禁止、3.3 V 掉电联锁/保持和主机信号电平转换。此图不是 3.3Vaux 供电电路，不假定 Gen5 或 Gen4 线束电性已通过。

## 核验

```sh
python -B -m unittest -v test_slot_reset
python -B slot_reset.py
python -B make_slot_reset.py
kicad-cli sch export netlist --format kicadxml -o test-reset.xml PD6-L1-PERST.kicad_sch
python -B make_slot_reset.py --verify test-reset.xml
```

已用 KiCad 重读、输出图面并逐网比对 XML，12 个器件、9 个网、32 个引脚连接匹配；4 项计算/状态测试通过。当前资料未验证 PCB 布线、完整 ERC、真实电源时序、热插拔和冷/热端启动。台架应同时量 J3 的 12 V、3.3 V、REFCLK 和 PERST0#，包含快/慢斜率、非零 CT 残压、上电前主机已释放、主机复位、供电先后颠倒、输入断开和重复掉电测试，确认再复制到其他槽。
