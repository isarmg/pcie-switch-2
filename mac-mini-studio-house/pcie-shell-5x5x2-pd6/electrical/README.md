# PD6 265H 主板：原厂球位和六盘高速接口底稿

本阶段产物可导入 KiCad 或用于复核线路，**不是完整主板原理图、PCB 或投板包**。不把未接的网标为通过电气验收。

## 可复现输入

- [Intel Core Ultra 7 265H SKU](https://www.intel.com/content/www/us/en/products/sku/241750/intel-core-ultra-7-processor-265h-24m-cache-up-to-5-30-ghz/specifications.html) 确认 FCBGA2049、28 条 PCIe 通道及封装平面尺寸。
- [Intel 842704-002 官方 PDF §1.6，第 24 页](https://cdrdv2-public.intel.com/842704/842704-002.pdf#page=24) 说明球位表为嵌入附件。下载公开 PDF 后用 `pdfdetach -saveall intel842704.pdf`，实际附件名 `842704-001_Ballout.xlsx`（另有电气规格和 GPIO）。[卷二](https://edc.intel.com/content/www/us/en/design/publications/core-ultra-200h-and-200u-series-processors-datasheet-volume-2-of-2/) 是寄存器参考，不是平台原理图。
- 原始 Ballout SHA-256 由脚本校验。Pinlist 的 A 列有三个标题覆盖的编号项；通过同一附件 Ballmap、唯一信号和 A 行坐标顺序还原 A3、A8 及 DY18，审计文件记录更正。以 2049 个唯一球位和 2049 个唯一原坐标作验收，但尚不使用未知焊盘工艺或假定位基准生成生产封装。
- [Intel 842704-002 图 22，第 189 页](https://cdrdv2-public.intel.com/842704/842704-002.pdf#page=189) 核对五个 Gen4 ×4 控制器和一个 Gen5 ×8 根端口；L2 先按 21–24 四条候选连接，不宣称 Gen5 根端口正式配置为 ×4、拆分或可同时启用。与 SATA/GbE 等发生复用的脚记录在 CSV。机内目标不启用占用这些通道的 SATA/GbE 模式，仍需平台固件验证。
- [SNIA SFF‑TA‑1009 4.1a 表 5‑3](https://members.snia.org/document/dl/26837#page=20) 提供盘端 1C 物理针号；资料明确是主机视角。采用六盘单端口连接，厂商线束对端针位尚未锁定。E1.S 12 V、3.3 Vaux、时钟、复位和管理边带不能用未经核实的高速线代替。

## 产物

- KiCad CPU 参考符号（2049 球）和 EDSFF 1C 盘端符号（56 针），用于原理图起草；两者均不绑定生产焊盘。
- 96 个高速信号端点：对 24 条 PCIe lane 的 TX/RX、P/N 标出真实候选 CPU 球、名称、复用类型及盘端针号。其余 16 个 PCIe 球不当成第七盘。CSV 中主板线束插座端子为空，PCB 尚未布线。
- 336 个盘端触点逐盘定义及测试。凡是复位、时钟、保护电源或管理状态未设计的，保留明确待定记录。
- 最新 265H／50 W 设计目标、无 PEX88096、无转接小板、分开可拔后 USB-C 接线方式不变。机械图和主板板框在上一级工程。

仍需完成：供电上电/掉电时序、VRM 瞬态与保护、SPI/EC 及可启用目标根端口的 BIOS、LPDDR5X 颗粒拓扑与训练、USB4/EPR 及六路线束定义、板叠层和布线。50 W 为整颗处理器的功率控制目标，不能代替 Intel 电气附件 Power_Rail_DC_Specifications 的瞬态电流及各电源域设计限制。完整电路经 ERC/DRC、通道分析和样机验收前不发布制造文件。

复算（Python 需 openpyxl；用 KiCad CLI 验证可加载符号）：

```sh
python -B -m unittest -v
python -B edsff_contract.py --out ./out
python -B intel_ballmap.py ./842704-001_Ballout.xlsx --out ./out
kicad-cli sym export svg --output ./out/preview/ ./out/PD6-265H-BALLMAP-REFERENCE.kicad_sym
```
