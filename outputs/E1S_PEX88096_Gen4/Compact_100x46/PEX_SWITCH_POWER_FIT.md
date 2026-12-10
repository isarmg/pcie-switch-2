# PEX88096 原参考电源在 100 × 46 mm 板上的布置验证

`route_switch_power.py` 从原 AIC 的转换 PCB 复制器件焊盘及网名，从 `POWER.schdoc` 核对料号和阻容参数。布置覆盖原电源电路的 61 个器件，原板的故障指示灯支路独立于这 61 个器件。TPS543C20 的 51.1 kΩ VSEL 电阻设定 0.9 V。TPS54821 的 20 kΩ 和 10 kΩ 反馈分压设定 1.8 V。两路各自经磁珠为模拟域供电。1.8 V 的 PGOOD 经 PR13 控制 0.9 V 的 EN，后者内部上拉。 [原 AIC 电路摘要](../Integrated_258V_Mainboard/PEX88096_REFERENCE_CIRCUITS.md) · [TI TPS543C20](https://www.ti.com/lit/ds/symlink/tps543c20.pdf) · [TI TPS54821](https://www.ti.com/lit/ds/symlink/tps54821.pdf)

| 电路 | 试装位置，mm | 原件 |
| --- | --- | --- |
| 0.9 V 稳压器 | B 面 (82.35, 35.55) | PU2 TPS543C20RVFR |
| 0.9 V 电感 | B 面 (92.94, 32.65) | PL4 IHLP5050FDERR47M01，0.47 µH |
| 1.8 V 稳压器 | F 面 (86.45, −2.65) | PU1 TPS54821RHLR |
| 1.8 V 电感 | F 面 (93.45, 2.1) | PL3 IHLP2525CZER2R2M01，2.2 µH |
| 开关芯片附近的两颗输出储能电容 | F 面 (11.8, −2.3) 和 (21, −2.3) | PC23、PC24，560 µF、2.5 V |

在雷电 4 连接已迁移的候选板上，共 59 个参考电源器件取得满足预检的布置。PC8 的 22 µF 输入电容与 PR9 的 10 kΩ 补偿电阻仍需位置。12 条局部线路通过 KiCad 的铜连接复核，包括 TPS3808 的 U9702.5 到 PEX88096 U23 的数字 0.9 V 取样，以及启动 Flash U9701.8 到 U34 的数字 1.8 V 支路。TPS54821 的补偿、反馈、PGOOD 和频率设置还有局部连接待布线。候选板与逐项报告在 `work/PEX_Regulator_Checked.kicad_pcb` 和 `work/PEX_Regulator_Checked.power.json`。

KiCad 对该候选板记录了 0 条几何错误。`work/PEX_Regulator_Checked_DRC.json` 仍列出尚未完成的飞线，主要涉及电源和地网络。

原参考预算中，0.9 V 数字和模拟域分别约为 29.54 A 和 7.887 A，1.8 V 数字和模拟域分别约为 2.653 A 和 4.250 A。0.9 V 如给路径总计 18 mV 的压降预算，37.427 A 下包括回流和过孔的总电阻须约在 0.481 mΩ 以内。45 mm 长、15 mm 宽的单层 1 oz 铜箔，室温下单方向约为 1.44 mΩ。跨板供电还需落实并验证多层铜、过孔阵列、回流、稳压器开关节点、环路与散热，再检查 56 个数字 0.9 V、61 个模拟 0.9 V、65 个数字 1.8 V、39 个模拟 1.8 V 的电源球及地球。 [原 AIC 电源球和参考工况](../Integrated_258V_Mainboard/PEX88096_REFERENCE_CIRCUITS.md)

当前候选供电仍保持原参考的保守功率预算。已验证的 PEX88096 SBR 字段用于选择端口宽度，公开样本里的时钟使能寄存器缺少可复用的板级未用 lane 掩码和断电验证。 [已验证的 ×4 启动配置](../UX5406SA_Adapter/SBR_X4/README.md) · [独立 SBR 实机记录](https://github.com/snailbrainx/pex88096-x16/blob/main/docs/sbr-format.md#other-registers-seen-port-0-page)

## 电源和地的局部布线进展

`work/PEX_Regulator_Controls_v2.kicad_pcb` 已补齐 61 个参考元件。PC8 位于 B 面 (67.5, 37.0)，PR9 位于 F 面 (83.4, 3.3)。修正 PU1 自定义散热焊盘的多边形索引后，新增 8 条 TPS54821 控制连接，20 条局部控制、取样和 Flash 电源支线均通过 KiCad 铜连接复核。该候选的几何错误为 0。

`work/PEX_Regulator_SwitchNodes_L2.kicad_pcb` 在保留这 20 条局部线路的基础上，接通 TPS543C20 的 5 个 SW 焊盘到 PL4，以及 TPS54821 的 2 个 PH 焊盘到 PL3。1.8 V 开关节点在 In1 使用局部铜区，PH11、PH12 各有 2 个激光孔，PL3.1 有 9 个。PC4 从原试装点移到稳压器 VIN 一侧的 F 面 (81.65, 3.95)。开关节点的铜厚、孔载流和有效环路需实测复核。

`work/PEX_Load_and_Return_On_Latest.kicad_pcb` 基于当前主板副本补上 PEX88096 的 4 个本地电源铜区。56 个数字 0.9 V、61 个模拟 0.9 V、65 个数字 1.8 V 和 39 个模拟 1.8 V 焊球已各自连通。799 个地球已接至共同回流平面。重新载入后，上游 17/17、下游 144/144 对线段，以及 12 个盘位各自的 6 个 12 V 触点连通性均通过原有检查。该分支承载芯片侧供电布线。

整套稳压器位置直接放入当前主板会遇到 30 处器件级布置或铜间距冲突。PU1 / PL3 与盘位供电器件相交，PC23 / PC24 与 U22 / U11 相交。PU2 位于 C315 附近，PL4 与 R9369 / R9374 相交。逐件结果在 `work/PEX_Regulator_Transplant_Conflicts.json`。整板仍需重新分配电源器件的位置、12 V 保护输入与主输出路径，并检查模拟磁珠、补偿、局部旁路和散热。

## 85°C 铜阻与散热约束

PL4.2 到 56 个 0.9 V 数字球中心为 70.823 mm，最远球为 75.935 mm。用 85°C 铜阻率、理想的 70 µm 铜箔和每层 35 mm 无收窄通道估算，源端电源与回流各 28 个过孔，受电端电源 56 个、回流 200 个。3、4、5 对供电及回流平面分别压降约 23.50、19.60、17.26 mV。18 mV 的预算还需要覆盖实际电流扩散、收窄、纹波和动态负载。计算原始数据见 `work/PEX_Regulator_SwitchNodes_L2.pdn.json`。

原 YI453215U121-8R0T 的厂商 DCR 表值为 10 mΩ。7.887 A 通过两颗并联的 0.9 V 模拟域磁珠，按此值理想均流压降约 39.44 mV。在数字侧为 0.900 V 时，距离模拟域 0.855 V 工作下限仅余 5.56 mV。单颗 1.8 V 模拟磁珠在 4.25 A 下约降 42.5 mV。85°C 时仅按铜温度系数估算，37.427 A 和 6.903 A 对应的电感绕组损耗约 2.0 W 和 1.18 W，另需计入交流与磁芯损耗。 [YJYCOIN 磁珠数据](https://yjycoin.net/product/high-current-ferrite-bead/) · [Vishay PL4](https://www.vishay.com/docs/34123/ihlp5050fd-01.pdf) · [Vishay PL3](https://www.vishay.com/docs/34104/ihlp-2525cz-01.pdf)

用户提供的 Broadcom V2.4 第 62–63 页给出全 lane 最坏参考功耗 45.597 W、115°C 结温上限、70°C 环境上限和 0.15°C/W 封装结到壳热阻。在 70°C 进风与 45.597 W 条件下，结到空气总热阻须在 0.987°C/W 以内。若界面材料按 0.10°C/W 估算，散热器到空气须在 0.737°C/W 以内，目标结温取 105°C 时须在 0.518°C/W 以内。封装顶面散热和固定受力需在整机装配条件下验证。 [Broadcom 器件资料](https://www.broadcom.com/products/pcie-switches-retimers/expressfabric/gen4/pex88096)
