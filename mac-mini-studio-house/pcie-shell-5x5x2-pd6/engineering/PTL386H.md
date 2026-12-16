# 386H 主板：六盘根端口与 96 GB LPDDR5X

[Intel 386H 产品规格](https://www.intel.com/content/www/us/en/products/sku/245529/intel-core-ultra-9-processor-386h-18m-cache-up-to-4-90-ghz/specifications.html)确认 386H 为 FCBGA2540，50 × 25 mm，20 条 PCIe（12 条 Gen5、8 条 Gen4）。别把 388H 的 12 条或 265H 的 28 条套过来。[Intel 平台手册](https://cdrdv2-public.intel.com/872188/872188-001.pdf#page=187)图 20 与第 188 页注 3 允许在已拆分根端口下用较窄的终端链路。

| 盘位 | 控制器配置 | 目标链宽 |
|---|---|---|
| L1 / R1 | A、B，各单个 ×4 根端口 | Gen4 ×4 各一盘 |
| L2 / R2 | C，拆分 ×2 + ×2 | Gen5 ×2 各一盘 |
| L3 / R3 | D，拆分 ×4 + ×4；两盘分别训练到 ×2，不把 D 配成四个 ×2 根端口 | Gen5 ×2 各一盘 |

四条 D 组通道不会计为额外盘位，确定两组的逻辑 Lane 0/1 与对接球位之前不把这两组落实成 PCB 走线。A 的四条全部用于盘位，不启用共享 Flex I/O lane 3 的原生 GbE。六个盘位的枚举、E1.S 具体盘型在 ×2 下的协商、TB4 共存还须验证。Gen5 ×2 与 Gen4 ×4 每盘编码后线速都约 7.88 GB/s 每方向，不是 SSD 带载吞吐。

[Intel 表 60](https://cdrdv2-public.intel.com/872188/872188-001.pdf#page=157)支持 H484 用四包 192 Gbit ×32 ODP 实现 96 GB 板载内存；不是 ARK 128 GB 上限直接套用于 LPDDR5X。PCB 放置仅画四个颗粒包络，锁定料号前不认定 9600 MT/s。需核对器件数据、精确球图、Power/Reset/WCK/DMI、Intel 板级走线与 BIOS/MRC。芯片主体高度采用 Intel 表 11 装前最大 1.266 mm 作几何占位；夹紧载荷、焊后高度和散热器设计须单独通过，尤其不能把资料中对更薄 PCB 的载荷条件套用给 1.6 mm 草案。

[逻辑约束与测试](ptl386h_contract.py)按 SKU 校验根分组、目标链宽、96 GB 组织和 GbE 冲突。Intel 指向 872188-001 PDF 内附球表；拿到工作簿并核对前，265H 的原理图符号、球位和电源时序不可复用。
