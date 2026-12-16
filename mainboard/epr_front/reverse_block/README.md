# 48 V EPR 母线防反灌分图

[原理图](PD6-EPR-Reverse-Block.kicad_sch)用于台架验证。位置：`EPR_BUS_OUT`（[输入 eFuse](../PD6-EPR-48V-EFUSE.md)输出）→ 理想二极管 → `EPR_BUCK_IN`。上游通过 PD 协商控制电源接入，本图负责下游保持电压高于输入时的反向电流关断；Q1 体二极管朝降压级，启动电流限值由完整电源链路校核。

- [TI LM74700-Q1](https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf) DDF 的 ANODE、EN 和 CATHODE 按 §6.3 以 60 V 推荐引脚边界验证。关断时间为芯片规格，端口反向电流峰值及积分电荷需台架测量。
- [BSC052N08NS5](https://www.infineon.com/assets/row/public/documents/24/49/infineon-bsc052n08ns5-datasheet-en.pdf) 是本分图的台架候选。用 25°C、10 V 栅压规格 5.2 mΩ 做 5 A 一阶估算约 26 mV、0.13 W。其门限最大 3.8 V 超过 TI §10.1.1.2.2 的轻载选型建议（2–2.5 V），因此 Q1 仍待定型；须验证轻载栅极稳定性、体二极管上电浪涌、热态压降及断开时两侧瞬态。
- C1/C2/C3 验证温度、偏压、容差后的有效值，目标各不低于 22/100/100 nF。保护选型及走线须使用线缆与外接源实测瞬态；电池回供状态也要覆盖。

## KiCad 复验

```sh
kicad-cli sch erc --exit-code-violations -o /tmp/reverse-erc.txt PD6-EPR-Reverse-Block.kicad_sch
kicad-cli sch export netlist --format kicadxml -o /tmp/reverse.xml PD6-EPR-Reverse-Block.kicad_sch
python check_reverse_net.py /tmp/reverse.xml
```

分图 ERC 0 错误、0 警告；5 个网络、20 个物理引脚和 2 个明确 NC 已逐一对账。装板瞬态和轻载测试待做。
