# J2 右侧直焊电源口：Molex 228658-0003 尺寸核验

> **旧层叠参考。** 下文使用 PCB 顶面 Z18.60 mm，不能用于当前带电池整机。现行端口基准及原厂图纸复算见 [整机版校核](REAR-PORT-DATUM-V2.md)。

[单品规格](https://www.molex.com/en-us/products/part-detail/2286580003)给出 1.60 mm 推荐板厚及 48 V；[系列资料](https://www.molex.com/content/dam/molex/molex-dot-com/ja_jp/pdf/datasheets/987651-6203.pdf#page=4)列出 48 V/5 A 和 USB 3.2 Gen 2（10 Gb/s）。因此仅作为 **J2 电源口候选**，不用于 J1 Thunderbolt 4。具体 EPR 工况的器件规格、温升、接触件并联分配及实机认证仍需验证；与规格表不能互相覆盖的 216989-0001 也不能替代，该[单品页](https://www.molex.com/en-us/products/part-detail/2169890001)标出 30 V 上限。

## 不能直接装入当前壳口

[Molex 图号 2286580001 Rev B1 第 1 页](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/228/228658/2286580001_sd.pdf#page=1)给出中心高 5.04 ±0.25 mm，配合口长边 8.34 mm（+0.06/−0.02）。将图纸的 PCB 顶面作为基准，与当前 [J2 固定开口](reports/rear-usbc-check.json)正视截面叠算：

| 比较项 | 结果 |
|---|---:|
| PCB 顶面 Z | 18.60 mm |
| 壳体口中心 Z | 25.40 mm |
| Molex 插口中心 Z | 23.64 mm |
| 中心落差 | 1.76 mm |
| 壳体遮挡插口下缘，名义／仅母座给定公差范围 | 1.03 mm／0.77–1.31 mm |

这是沿插接轴投影的**必要条件**，未计机壳公差、长边的圆角、插头外壳、焊接后倾斜或实际插入行程；连最有利的标注公差也过不了这一条件。若只算对中，PCB 上表面需抬到 Z 20.36 mm，但这不是推荐修改：不应为单一候选打破另一端口共基准或原层间间距。仍按现行 **6.8 mm 中心高、76.2 mm 双口间距、竖装且直接焊在系统 PCB** 继续筛件。本轮未改 CAD、焊盘、外壳或电路。

复算：`python -B qualify_rear_power_port.py`；`python -B -m unittest -v test_qualify_rear_power_port`。结果见 [审计 JSON](reports/rear-power-molex-228658-audit.json)。
