# 后置 USB‑C：整机版主板基准与候选母座校核

以[当前整机](PD6-DUAL-VAPOR-CHAMBERS.md)为准：主板底面 **Z25.2 mm**，顶面 **Z26.8 mm**；双口中心 **X±38.1 mm / Z25.4 mm**，开口长向沿 Z，名义高度 **9.8 mm**（Z20.5–30.3）。相对主板顶面的目标不是旧独立壳体用的 +6.8 mm，而是 **−1.4 mm**；相对底面是 **+0.2 mm**。这轮未移动端口，也未改变支架、壳体或主板。

## 原厂图纸对照

[GCT USB4200‑03‑A](https://gct.co/connector/usb4200) 是直接贴装、竖着插入的 Flag 母座。[GCT Rev A 原图第1页](https://media.digikey.com/pdf/Data%20Sheets/GCT%20PDFs/USB4200.pdf#page=1)标注安装面至口中心 5.05±0.25 mm、正面配合口长 8.34 mm（+0.06/−0.02）。PDF SHA-256 `130501c2cc79ff8080efe67f1c091f9f0d6aacb5035f4819b12a2b1ab5a79f8a`。GCT 标称 48 V DC/5 A、USB 3.2 Gen 2 10 Gb/s，故仅可进入右口 J2 的电源候选筛查，不能当左口 J1 的 USB4/TB4 40 Gb/s。该部件额定值与整机 EPR 合规是两件事。Molex 采用[此前核验的原图](REAR-POWER-CANDIDATE.md)参数，不把旧壳体结果复用到新总成。

| 型号 | 正装插口中心 Z | 正装最少遮挡上缘 | 底面镜像的最低遮挡下缘 |
|---|---:|---:|---:|
| GCT USB4200‑03‑A | 31.85 mm | 5.46 mm | 4.26 mm |
| Molex 228658‑0003 | 31.84 mm | 5.45 mm | 4.25 mm |

“最少”仅取母座图纸标注允许的有利公差组合，用名义壳体开口；不把板公差、壳孔圆角与插头外径有利偏差合并，也不说已检验插头。底面镜像只是几何反例，不是电路、焊盘、固定或装配建议。GCT 另外两款 Flag 为 USB 2.0；[Stewart SS‑52400‑008](https://www.cinch.com/products/ethernet-usb/connectors/usb-connectors/ss-52400-008) 只有 20 V 厂商额定，不能替代 J2。40 Gb/s 料号如 [Amphenol 12402094E512A](https://www.amphenol-cs.com/product/12402094e512a.html) 属普通横向开口的 Mid Mount，不可仅凭速率或中心高视为竖向直装替代件。

## 支架侧的内伸限制

对现行上半支架实体做截面探针：两口中心附近 ±0.01 mm、Z22–23 mm，支架朝壳外的最远端 Y59.8879，壳外轮廓到 Y63.2956。端面若齐平，可用内伸约 **3.41 mm**；若沿用旧外观站位、端面外凸 0.7 mm，则约 **4.11 mm**。这是该截面在最外支架边界前的名义长度，不是整个插口的 3D clearance。举例，若某候选在该截面连续占满 GCT 鼻段标注的整个轴向长度，鼻段最短 4.40 mm 就会超过 4.11 mm；实际鼻段是不是实料、局部形状是否能避让，必须读真实 3D 或剖面，不把此比较当作 GCT 本体实测相交。

**未批准母座。** 保留两孔和支架。后续须有姿态正确的竖向、板边下沉结构，使端口中心位于板顶下约 1.4 mm，而且不得占用上述支架区；J1、J2 分别核对 USB4/TB4 与 EPR 电气。无合格资料不能定 PCB 焊盘。未做整机插拔、温升或高速电气试验。

复算：`python -B rear_port_datum_v2.py --cad`（CadQuery；使用当前总成 JSON 及支架定义）。四项断言与两侧实体截面已通过，见 [审计值](reports/rear-port-datum-v2.json)。
