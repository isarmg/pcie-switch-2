# 100 mm 底座：后续选型所需证据

本页接续[两套 STEP 的机械试排](DOCK-MECHANICAL-FIT.md)，不更换现行机壳或材料。约 200 W 是制冷目标；风扇、冷凝器和电源应按实际热端负荷一起验收，而非按 200 W 排热。

| 备选 | 能确认的事实 | 现在不能定型的原因 |
|---|---|---|
| RIGID QX1903VDL(H)，48 V 直立 | 原厂图从脚基准至吸气肩约 89.7 mm。将安装面由 Z18 下沉 8–10 mm，且把吸气端移到接触冷板之外，吸气肩仍高于 Z97 顶框内面约 2.7–0.7 mm。 | 该值尚不含未标出的管帽高点与脚垫装配基准。需要实际装配总高、吸排气和端子包络，以及 DC3010-01 驱动板、插头和插拔空间尺寸。 |
| RIGID QH2802VDL，24 V 卧式 | 原厂规格按卧式和减振脚使用；目录中约 210 W 的低速读数没有给出底座目标蒸发/冷凝工况对应的输入，低速压力限制也不足以支持按约 54.4°C 冷凝套用该点。 | 需要约 1–2°C 蒸发、54.4–60°C 冷凝时的转速—冷量—输入功率数据，以及驱动和脚垫装好后的总高。TDK 的 48→24 V 模块只是供电候选，不能替代专用驱动；300 W 标称受指定气流、当地温度和启动电流约束。 |
| Alcoil C2.6×4×1.25S 冷凝器 | 小档约 66×117×32 mm，图纸接口方向的尺寸 B 为 123.4 mm，能进入当前 129 mm 分区；尚不含实际弯头。按 R134a 厂家工况表，40°C 进风、约 54.4°C 冷凝、实际 70 CFM 时估计排热约 363 W，芯体压降约 274 Pa。 | 对约 352 W 的参考热端负荷，理论余量约 11 W，还没计滤网、导风罩、热回流。它是全铝性能参照，不替代铜管翅片方案；下一档 B=174.2 mm，不能沿用当前分区。 |

优先补齐 QX19 的整机装配图和驱动尺寸，同时在封闭导风罩里测候选冷凝器的风量与压差；厂家自由风量不是整机风量。本页是机械/热工程筛选，不用于市电接线或制冷剂装配。

原厂资料：[QX19 外形与性能链接](DOCK-MECHANICAL-FIT.md#原厂图和数据)、[QH2802VDL 规格](https://uploads.strikinglycdn.com/files/f442f025-dd00-40cf-8d20-268a4e9d0bd8/Horizontal%20QH2802VDL%20Specification.pdf)、[TDK I7C 降额曲线第 19 页](https://product.tdk.com/system/files/dam/doc/product/power/switching-power/dc-dc-converter/specification/i7c_spec.pdf#page=19)、[Alcoil 厂家冷凝器表](https://www.evapco-alcoil.com/sites/evapco-alcoil.com/files/inline-files/Alcoil_MicroCondenser_Product_Brochure.pdf)。
