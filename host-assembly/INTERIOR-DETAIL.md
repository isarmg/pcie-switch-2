# SSD 和主板机械校核

整机的 SSD 不是 1.57 mm 裸板。六个盘位使用带双面主要器件的 [Micron 7450 E1.S 机械参考 STEP](cad/parts/micron-7450-e1s-mechanical-reference.stp)，独立 STEP 把 PCB 及 18 个主要元件轮廓列成单独部件。器件在 XY 平面的轮廓按 [Micron 7450 技术规格第 13 页图 6](https://assets.micron.com/adobe/assets/urn%3Aaaid%3Aaem%3Ad133a40b-b36c-4b17-b768-659acc4d4bca/renditions/original/as/7450-nvme-ssd-tech-prod-spec.pdf#page=13) 取比例；每面器件高度按 [SFF-TA-1006 Rev 2.0](https://members.snia.org/document/dl/26956#page=13) 的 2.10 mm 限值检查，不视为具体元件的实测高度。名义模型厚 5.77 mm，PCB 正公差计入后为 5.90 mm；盘位仍预留 6 mm。小型被动件、焊点及触点镀层不在模型内。

Micron 7450 是 Gen4 机械参考，不是项目的 Gen5 采购规格。原参考 [Solidigm D7-PS1010 E1.S](https://www.solidigm.com/content/dam/solidigm/en/site/products/data-center/product-briefs/e1-s-product-brief/d7-ps1010-e1-s-product-brief.pdf) 厂商仅列 9.5/15 mm，两层 6 mm 盘位无法容纳。当前未核实能直接用于本机械条件的 Gen5 商品型号。原 [1C 机械基准裸板](cad/parts/e1s-5.9mm-reference-pcb.stp) 单独保留供核对。

两块均热板之间的铜块与中间均热板在整机中合为一个实体；靠 CPU 的独立均热板保留。这个 [一体式几何](cad/parts/storage-mini-middle-vapor-chamber-copper.stp) 不是密封腔、焊接或钎接工艺图。[模型重开记录](reports/storage-stack-check.json)。

主板仍是 [KiCad 机械工程](../mainboard/PD6-386H-host-mechanical.kicad_pcb) 和 [裸板 STEP](../mainboard/cad/storage-mini-kicad-bare-board.stp)，并非已布线 PCBA。盘位连接参见 [E1.S 接入主板](E1S-CONNECTION.md)。
