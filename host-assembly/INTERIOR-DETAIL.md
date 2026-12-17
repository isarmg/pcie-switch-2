# 内部件模型及选型校核

## 六块 E1.S

- [5.9 mm 规格的裸 PCB 参考模型](e1s-5.9mm-reference-pcb.stp)：依据 [SFF-TA-1006 Rev 2.0](https://members.snia.org/document/dl/26956) 图 5-1、表 5-1 及图 6-1，保留 111.49 × 31.5 mm 主板形、1.57 mm 卡边厚度、1C ×4 插舌及其斜角、4 个 Ø1.9 mm 安装孔。6 mm 仍是每个盘位的机械高度预算。
- 整机将两层的六块 SSD 占位矩形替换为上面的裸板形。沿用原盘位及插入方向。用原来的最大包络做禁止侵入校核，不能拿可见裸板的空隙当布线空间。
- SNIA CAD-TA-1006 下载包只含 9.5/15/25 mm 版本，未用于替代 5.9 mm 板形。现有模型不含具体商品的 NAND、控制器、电容、触点镀层或散热套件；每个插舌与原来未开口的同位母座包络重叠约 105.13 mm³，除此之外未检出 SSD 实体干涉；这不是母座实际配合验证，不可用于下单加工。
- 原功耗参考中的 [Solidigm D7-PS1010 E1.S](https://www.solidigm.com/content/dam/solidigm/en/site/products/data-center/product-briefs/e1-s-product-brief/d7-ps1010-e1-s-product-brief.pdf) 无可核实的 6 mm 版本：厂商列出 9.5 和 15 mm。如强行换入 9.5 mm，两层各超 3.5 mm，仅盘厚就要额外 7 mm，不能沿用当前堆叠。公开规格确有 [Micron 7450 E1.S 5.9 mm](https://assets.micron.com/adobe/assets/urn%3Aaaid%3Aaem%3Ad133a40b-b36c-4b17-b768-659acc4d4bca/original/as/7450-nvme-ssd-tech-prod-spec.pdf)，但其 PCIe Gen4 不能作为 Gen5 选型结论。

## 386H 主板

现有 [KiCad 文件](../mainboard/PD6-386H-host-mechanical.kicad_pcb)只有 Edge.Cuts 与器件位置图形，没有 footprint、pad、model 或走线。KiCad CLI 实际导出的[基板 STEP](../mainboard/storage-mini-kicad-bare-board.stp)为 119 × 119 mm、FR-4 实体厚 1.53 mm，板文件总厚标称 1.60 mm。该导出没有装配件。在整板原理图与准确 BOM 就绪前，整机仍保留原有带端口避让的主板实体及标称器件高度。不得把 KiCad 的裸板导出或现有封装包络标成 PCBA。
