# 386H 主机：厂商公开资料核对与 48→20 V 样机入口

本次不改 386H、96 GB、六盘、80 Wh 电池或端口定义；以下是可核对的设计资料和下一步验收边界，不是原理图/PCB 生产版。

## CPU 和内存

- [Intel 872188 Rev.001 §2.1，p.25](https://cdrdv2-public.intel.com/872188/872188-001.pdf#page=25) 指向 **872188-001_Ballout.xlsx**。能核对公开版正文和附件名，不等于取得工作簿；之前实际取得的 Rev.002 的附件并无球位表，现仍没有 386H 焊球坐标。
- [Intel Panther Island 官方简报 §1.4，pp.7–8](https://builders.intel.com/docs/networkbuilders/intel-core-ultra-series-3-mobile-reference-design-panther-island-1773151952.pdf#page=7) 找到原理图 PDF **850939**、Cadence **850940**、PCB 布局 **850944**、BOM **850945**；简报 §3 表明详细文件走 Intel 授权流程。官方板的公示配置是 PTL-U/H、170×170 mm、12 层、64 GB LPDDR5X-7500，不能直接充当本项目 386H 的 96 GB/六盘布线。
- [Intel 平台手册表 55](https://cdrdv2-public.intel.com/872188/872188-002.pdf#page=153) 的组织仍是四颗 192 Gbit ×32、ODP、两 rank。 [Micron 官方目录](https://www.micron.com/products/memory/lpddr-components/lpddr5/part-catalog) 中 MT62F6G32D8DV-020D:B 为 192 Gbit ×32、9600 MT/s；同系列 -018D:B 目录值约 10.7 GT/s。目录使用 LPDDR5 分类；不能据分类或速度单独证明料号是否符合目标 LPDDR5X 模式，也不能证明 Intel MRC 支持。列为需进一步核对完整型号、封装文件和训练的候选，不锁采购。

## 电源可先独立验证

| 官方参考 | 厂商测量实际对应 | 用法 |
|---|---|---|
| [TI PMP11494](https://www.ti.com/tool/PMP11494) / [测试报告](https://www.ti.com/lit/pdf/TIDUBH5) | 45–51 V 输入、24 V 12 A 连续；15 A 只标 1 秒，报告给 6→12 A 与 0→12 A 阶跃，以及 48 V/24 V 12 A 无风热像 | 第一参考：有 12 A 连续电流和阶跃证据。重做输出目标/反馈补偿、应力与散热，不能照抄 24 V 版。 |
| [TI PMP31431](https://www.ti.com/tool/PMP31431) / [SLVT244](https://www.ti.com/lit/ug/slvt244/slvt244.pdf#page=5) | 44–52 V 输入，24 V 9.5 A，86.5×40 mm 四层；48 V 输入/9.5 A 输出运行十分钟后，红外图热点约 97°C | 体积和热的对照：电流低于本机标称压力点的约 10.26 A，且它的温度不是本机温度。不能用约 97.7% 峰值替代整条供电路径的效率，更不能按面积直接判散热。 |
| [TI TPS26750AEVM](https://www.ti.com/product/TPS26750A) | 48 V/5 A EPR 协商和电源方向的独立测试平台 | 参考它验证协议、线缆及合同退回；它不替代 20 V 总线与电池接续。 |

按 [整机现行预算](../SYSTEM-DESIGN.md)，CPU 30 W + 6×25 W + 15 W、SYS 下游 95%，20 V 母线需 205.26 W（10.26 A）。保留 3 W 时输入口到 SYS 总路径必须交付 208.26 W：

- 48 V 标称且限 225 W：整路径最低 92.56%。
- 45.6 V 且限 4.8 A：输入最多 218.88 W，整路径最低 95.15%。低于此值，4.8 A 内控下不能全盘 25 W，仍按原方案降载。这里整路径指从主机输入口到 20 V SYS，已含输入保护和转换损失，不能用厂商仅测变换器的效率直接代入。

第一套供电样机以 48 V EPR 满载、输入跌落与电池接续为主；20 V SPR 若保留，只是另行验证的降级状态。20 V 名义输入经单纯降压不能保证稳住 20 V，不能继承满载档；先验证电池续供和源失联，不把掉压时由软件轮询当唯一保护。测试需覆盖动力与控制同时失联、弱电芯限制、热稳态和最远盘位的写入供电连续性。没有测试波形前，不将参考板或预算称为本机实测。
