# CPU / 内存稳压区供电与低速交接

[可编辑 KiCad 验证板](vrm-handoff.kicad_pcb)沿用整机机械版外轮廓。CPU 和四块内存位置只保留轮廓，不设置球号、焊盘、封装、供电域或片内连接；两面铜层各设五个禁布区。底座热仿真也只使用等效热负载，不使用未经验证的球位。

| 线 | 实际布线终点 |
|---|---|
| 20 V SYS / 返回 | 从主电源区分别到 CPU 稳压区和内存稳压区旁的双面交接点；2.4 mm 宽。20 V **不是**CPU 或内存芯片供电电压，不可直连芯片。 |
| CPU 与内存各 EN / PG | 从 EC 预留区分别到稳压交接点，共四根低速线；仅做走线和测试点。电平、驱动方向、时序、上下拉及芯片最终电源域仍要按实件匹配。 |

## 验证

- KiCad 10.0.8：0 违规、0 未连。向 CPU 禁布区故意加线的反例产生禁布错误，证明规则启用。14 个电气交接焊盘都在禁布区外，不是量产连接器。旧机械裸板不变。
- [48 工况静态仿真](feed-simulation.json)：使用实际走线长度和宽度，扫 19–21 V、35/70 μm 铜厚、25/85°C 和等效稳压负载。20 V 标称点 CPU 交接约 19.972 V，扫描中铜线最大压降约 63.5 mV、最大损耗约 0.218 W。模型只含铜线电阻与恒功率负载，不含焊点、过孔、转换器动态、局部温升或真实芯片，不能据此放行电源完整性。
- 复算（KiCad 10、Python 3，在此目录）：

```sh
python3 make_vrm_feed.py ../../PD6-386H-host-mechanical.kicad_pcb vrm-handoff.kicad_pcb
kicad-cli pcb drc --exit-code-violations vrm-handoff.kicad_pcb
python3 -B simulate_vrm_feed.py
```

## 386H 球位检索

[Intel 数据手册 §1.6](https://cdrdv2-public.intel.com/872188/872188-001.pdf#page=24) 指向 **872188-001_Ballout.xlsx**。公开第三方检索未找到可验真的坐标对信号表。对照：[联想 P16s Gen 5 386H 机型](https://psref.lenovo.com/Detail/ThinkPad_P16s_Gen_5_Intel?M=21XF000VBO)和[研华 AIMB-234](https://advdownload.advantech.com/productfile/PIS/AIMB-234/file/AIMB-234_DS%28042926%2920260429114911.pdf)没有球位映射；[宏碁公开服务指南](https://global-download.acer.com/GDFiles/Document/Lifecycle%20Ext.%20Guide/Lifecycle%20Ext.%20Guide_aCer_1.0_A_A.pdf?BC=ACER&LC=en&OS=ALL&SC=AAP_9&Step1=&Step2=&Step3=PREDATOR+PHN16S-I51&acerid=639082132909057276#page=44)有 Panther Lake 方框图与 BGA2540 封装描述，不是生产原理图。拿到可核验、与实际料号和封装匹配的表后，还须核对电源时序、内存规则和高速设计指南，才可完成芯片级布线。
