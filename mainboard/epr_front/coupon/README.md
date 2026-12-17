# TPS26630 EPR 下游 eFuse：独立布线样板

[可编辑 2 层 KiCad PCB](PD6-eFuse-coupon.kicad_pcb)，28 × 20 mm，TPS26630RGER、10 个无源件及 7 个台架焊接端子。按 [上级原理图](../PD6-EPR-48V-eFuse.kicad_sch)做物理布线：输入、输出在顶层，无高电流换层，四个参考热过孔与底层地；输入、输出的主干 1.5 mm；QFN 高电流引脚各有独立 0.30 mm 短支线合并。U1 尺寸按 [TI 数据表](https://www.ti.com/lit/ds/symlink/tps2663.pdf) RGE0024H、图纸 4219016/A 的示例铜皮几何。四个露焊盘内镀通孔须让打样厂确认塞孔/盖孔和焊膏开窗方案，不能把当前焊膏作为生产钢网放行。

**台架子板，不是可投产主板。** 只接在已获授权且有反向电流隔离的 EPR 输入之后；J1 不是 USB-C 插座。先用带限流、隔离防误触并受控上下电的台架。J1–J7 是夹具线焊盘，不是选定的电源连接器。不可把导线悬挂应力转给焊盘。规定的 4.8 A 是压降扫点，并非已完成持续电流或温升验证。原理图限流也不是 USB PD 的 5 A 合同限流。需先完成短支线和封装热点验证、回路及地压降、热过孔和焊点检查、实际叠层与安全间距审查、过压尖峰、反灌、故障隔离。最终无源件 MPN、安装和整机布线另行验证；标准 KiCad 几何 DRC 并不证明绝缘要求。

回读见 [DC 结果](dc-traces.json)：
- 板级 DRC 0 错误、0 警告、0 未连接；原理图 ERC 0 错误、0 警告；PCB 与从原理图独立导出的 KiCad XML 逐点对比，10 个网络、34 个原理图引脚完全一致。七个台架端子作为额外定义校验。
- 82 段铜线、15 个过孔。按 PCB 实际长度和宽度，输入和输出中心线电阻在 20°C、35 µm 完成铜厚时合计 10.19 mΩ；4.8 A 对应约 48.9 mV、0.235 W。100°C、28 µm 假设下约 80.4 mV、0.386 W。结果不包含 eFuse 导通电阻、焊盘与电流拥挤、焊接接点、B.Cu 回流或热/瞬态；不是 SPICE、热仿真或实测。

## 复算

在 `mainboard/epr_front`，KiCad 10 配置中注册上级自定义符号库（同[原理图说明](../PD6-EPR-48V-EFUSE.md)），并准备 KiCad 标准封装库表。Ubuntu 的生成命令使用系统 Python `pcbnew`：

```sh
kicad-cli sch export netlist --format kicadxml -o /tmp/efuse-source.xml PD6-EPR-48V-eFuse.kicad_sch
kicad-cli sch erc --exit-code-violations -o /tmp/efuse-erc.txt PD6-EPR-48V-eFuse.kicad_sch
cd coupon
/usr/bin/python3 route_efuse.py
kicad-cli pcb drc --exit-code-violations -o /tmp/efuse-drc.txt PD6-eFuse-coupon.kicad_pcb
/usr/bin/python3 verify_coupon.py /tmp/efuse-source.xml
```

带制造库的独立目录保留参考铜皮与 KiCad 可编辑装配；不输出生产 Gerber。
