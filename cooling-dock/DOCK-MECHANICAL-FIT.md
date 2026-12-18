# Studio 制冷底座：实体选型审查

两案都是 **200 × 200 × 100 mm（含地脚）** 的独立底座，不是主机结构，也不是投产图。桌面 Z0，外壳普通底面 Z15、内底 Z18；Z97–100 是可拆的 3 mm 顶框，127 mm 方形的主机接触冷板与外顶面平齐，其中央支撑占 Z94–97。底座底面进风，三个非维修立面连续闭合；右侧局部排风及电源/USB-C/双按钮位置。共三台风扇（两冷凝，一电源），内置 LOP-600-48。接触冷板不等于已设计完成的蒸发器。

| 装配检查 | Aspen H28 原厂卧装 | RIGID QX1903VDL(H) 原厂立装 |
| --- | --- | --- |
| 100 mm 实体结果 | 原厂 CAD 有 29 个有效实体；拆开之前局部底板、下沉托盘重排后，与测试件无实体相交，裸机到冷板下侧 3.244539 mm | 立装，主壳和进气侧是按图自建参考件。进气管肩到脚基准 89.7 mm；78.7±1 mm 是主壳排气管上沿，不是总高。若脚基准放 Z8，图纸管肩达到 Z97.7，比顶框底高出 0.7 mm，实际管帽更高；未计插座、足垫。不能判通过 |
| 控制器 | 原厂 48 V 驱动 101.6×78×25.4 mm；固定布局按 2 mm 网格及 0.75 mm 外形裕量扫描：100/105/110/115/120 mm 为零，125 mm 首次命中（1,288 位置；最大裕量约 1.245 mm）；另需接线维护空间。这不是所有布局的最小高度 | 原厂确认 DC3010 适用，未找到原厂外形图，未放入 STEP |
| 底部冷凝进风 | 2586.4 mm²；按 65% 净开口、60 CFM，几何风速约 16.84 m/s。加大入口无法单独消除冷凝器下沿节流 | 5280 mm²；相同假定约 8.25 m/s，不是实测风量 |
| 压缩机拆装方向 | 卸上盖/冷板后，裸压缩机向上取出几何包络通过 | 卸上盖/冷板后，两原厂尺寸参考件的竖直取出投影不撞已建模部件；线束/管路不含在证明内 |
| 热性能 | H28 曲线近 55°C 冷凝/1.5°C 蒸发/3000 rpm：现有工况读图约 200 W 制冷、约 161 W 压缩耗电，冷凝侧约 361 W | 原厂表：54.4°C 冷凝、1.67°C 蒸发、35°C 环境，4000 rpm 207 W 制冷/114 W 输入；4500 rpm 233/119 W。升温到 40°C 环境或接触冷板温度性能仍需验证 |

两案都未把接地/市电安规间距、冷媒连接与实际端子接插、公差/减振、防凝露、PD 240 W 同时满载、风道实测当作已通过。风扇规格的 53 CFM 为自由风量，600 Pa 为堵转静压，不是同时成立的工作点。温控要利用环境温湿度/接触面温度设露点下限。试制前要有可测的散热冗余与风量验证；本模型不用于接线或压力装配。

## 可重复验证

CadQuery 2.7：
- `python dock_envelope_gate.py --out OUT`：原压缩机假外形对照，故意有碰撞。
- `python dock_h28_repack.py --oem-h28 OEM_STEP --out OUT`：对独立下载的 OEM STEP 逐零件做布尔校核，再输出**不含 OEM 源实体**的 70 实体自产 STEP。
- `python dock_qx19_fit.py --out OUT`：自建圆柱尺寸参考、 chassis/风道，22 实体回读；JSON 明示尺寸碰撞及未装入的驱动。该 STEP 不是成品，也不隐去与顶框的尺寸冲突。
- 每个 JSON 可核结果和对应 STEP 字节 SHA-256（不同运行写入时间可能更改 STEP 文件哈希）。

## 原厂图和数据

- [Aspen H28 2026 规格](https://www.aspencompressor.com/_files/ugd/87858f_7bb0f0bc744344fdbc77687c7d75dcc3.pdf)，[卧式压缩机及原厂 CAD](https://www.aspencompressor.com/horizontal-compressors)。OEM STEP 是 H28-24-4101 24V 机械参照；48V 版本的连接线接口和机座应在定型前逐项复核。
- [RIGID QX1903VDL(H)外形图，第5个 PDF 页面](https://uploads.strikinglycdn.com/files/85a578ab-936f-4547-9c36-33dd290668be/48V%20QX1903VDL%28H%29%20Spec..pdf)，[性能表](https://uploads.strikinglycdn.com/files/85a578ab-936f-4547-9c36-33dd290668be/QX1903VDL%20Characteristic%20Curve%20%281%29.pdf)，[DC3010 原厂应用页](https://www.rigidhvac.com/store/products/48v-controller-dc3010)。
- [明纬 LOP-600 外形及散热条件](https://www.meanwell.com/Upload/PDF/YFC-LOP01_en.pdf)，[山洋 9GA0624P1K03](https://products.sanyodenki.com/en/sanace/dc/dc-fan/9GA0624P1K03/)。
