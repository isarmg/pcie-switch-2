# PCIe 6.0 设计基线：5 × 8 × 2 英寸 / 15 槽 E1.S

当前为拓扑、材料和预布线预算，不是可投板版。现有外壳和旧版工程不改动。RevW 的 PEX90064 假球图不可用于新板。

## 链路与器件

- 主机：外置、确实提供 Gen6 的主机接口，优先预留 x16，另核算 x8。AMD EPYC 9006 可作外置主机平台参考，不计划塞进外壳。258V 不能跑 Gen6；现有 U9001 至 PEX88096 上行只有 x4，且 PEX88096 本身是 Gen4。壳上 USB-C 不视为本机 Gen6 上行接口。
- 交换机：Broadcom PEX90104 为 Gen6、104 lane 的首选候选。15 个 x4 加 x16 上行共 76 lane，x8 上行为 68；两案都需要确认至少 16 个逻辑端口及官方端口切分，不能由总 lane 数推定球位或任意分组。若改成 12 个 x4 加 x16，则为 64 lane。
- E1.S：优先核实现有 Samtec HSEC6 的具体料号、推荐焊盘、连接器和主机端入口的 Touchstone 模型。HSEC6-DV 系列明确支持 Gen6，不等于旧 PCB 焊盘和链路已经达标。
- SSD：PS1010 仍可用于 Gen5 联调；Gen6 验证可选 Micron 9650 PRO E1.S。已核实其两种原装 E1.S 厚度为 9.5 和 15 mm，不能按原 8 mm 节距堆叠。15 盘仅按 9.5 mm 无间隙已需 142.5 mm，超出当前朝向的 123 mm 内短边；保留外壳不代表原朝向已通过装配。最终按实际硬盘与母座的装配尺寸校核，不用裸盘估值放行。

## 超低损耗叠层

以 Panasonic MEGTRON 8 R-579Y(U) 为首选材料等级，而非已获板厂确认的成品叠层。厂商数据为 14 GHz 下 Dk 3.08、Df 0.0012，按其测试法。采购/投板前必须锁定对应芯材和半固化片的压合厚度、玻纤样式、树脂含量、实际铜箔粗糙度及公差，至少取得到 16 GHz 的设计 Dk/Df 或插损 coupon 曲线；不能把 14 GHz 的典型值当成 16 GHz 保证值。层数不继承旧版的假定值，以两端逃线、连续参考地、回流路径与板厂能力选定。

高速对同层对称、跨层同步、邻近参考地过孔，避免穿越平面缝隙。用板厂实际叠层场求解线宽/线距，并提取 BGA escape、过孔残桩/反焊盘、AC 电容焊盘与 E1.S/上行连接器。确认最远槽位和最差层，验证 Sdd21、回损、模式转换、串扰与 PAM4 眼图/均衡；最终以适用测试点及完整通道掩模判定，不能把 PCI-SIG 公共示例的 32 dB 当板内铜线额度。

## 已完成的预布线计算

`python scripts/pcie6_prelayout.py` 输出端口预算与 16 GHz 均匀带状线的介质损耗敏感性。它不含铜损、粗糙度、连接器、反焊盘、残桩、封装、串扰或眼图。Gen6 64 GT/s PAM4 使用 32 GBd、16 GHz 奈奎斯特；旧 Gen4 TX0 结果不可外推。

进入真实接线前仍需 PEX90104 正式球图、端口分组、参考电路、供电和时序、EEPROM/固件、封装及 TX/RX 模型，连同实际板厂叠层和连接器资料。不得用假球位生成生产 PCB。

## 原厂资料

- [PCI-SIG：Gen6 规范](https://pcisig.com/pci-express-6.0-specification)
- [Broadcom：PEX90104](https://www.broadcom.com/products/pcie-switches-retimers/expressfabric/gen6/pex90104) / [PEX88096](https://www.broadcom.com/products/pcie-switches-retimers/expressfabric/gen4/pex88096)
- [Intel：258V](https://www.intel.com/content/www/us/en/products/sku/240957/intel-core-ultra-7-processor-258v-12m-cache-up-to-4-80-ghz/specifications.html) / [AMD：EPYC 9006](https://www.amd.com/en/products/processors/server/epyc/9006-series.html)
- [Panasonic：R-579Y(U)](https://industrial.panasonic.com/ww/products/pt/megtron/models/R-579Y%2528U%2529)
- [Samtec：HSEC6-DV](https://www.samtec.com/products/hsec6-dv)
- [Solidigm：PS1010](https://www.solidigm.com/products/data-center/d7/ps1010.html) / [Micron：9650](https://www.micron.com/content/dam/micron/global/public/products/storage/ssds/data-center/9650/9650-nvme-ssd-product-brief.pdf)
