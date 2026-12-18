# Storage Mini

127 × 127 × 50.8 mm 的六盘 E1.S 存储主机，配 200 × 200 × 100 mm 独立制冷供电底座。

| 部分 | 目录 | 直接打开 |
| --- | --- | --- |
| 主机装配 | [host-assembly](host-assembly/) | [正放 STEP](host-assembly/cad/assemblies/storage-mini-upright.stp) · [硬盘朝下 STEP](host-assembly/cad/assemblies/storage-mini-ssd-down.stp) · [电池支架 STEP](host-assembly/cad/parts/storage-mini-battery-holder.stp) |
| G4 外壳 | [mac-mini-studio-house](mac-mini-studio-house/) | [壳体 STEP](mac-mini-studio-house/cad/storage-mini-housing-body.stp) · [SSD 盖板 STEP](mac-mini-studio-house/cad/storage-mini-ssd-cover.stp) |
| 386H 主板 | [mainboard](mainboard/) | [机械排布 KiCad PCB](mainboard/PD6-386H-host-mechanical.kicad_pcb) · [六盘 E1.S 接口原理图](mainboard/PD6-386H-Storage-Media.kicad_sch) |
| 制冷供电底座 | [cooling-dock](cooling-dock/) | [底座结构与风道](cooling-dock/README.md) |

[总体设计：架构、接口与功率预算](SYSTEM-DESIGN.md)

主机采用 Core Ultra 9 386H、96 GB 板载目标、两层六盘 E1.S、两块 2 mm 均热板和装 8 节磷酸铁锂 18650 的 19 mm 电池舱。USB-C PD EPR 额定 48 V / 5 A。底座为底部进风、单侧排风，200 W 制冷是设计目标。

## 主机目录
- [整机装配与安装验配](host-assembly/cad/assemblies/)
- [可单独打开的零件](host-assembly/cad/parts/)
- [现行电池支架与验配](host-assembly/BATTERY-CONTOUR-CRADLE.md) · [单独的装壳验配 STEP](host-assembly/cad/assemblies/storage-mini-battery-holder-fit.stp)
- [生成源码](host-assembly/source/) · [校核报告与文件摘要](host-assembly/reports/)
- [当前壳体零件](mac-mini-studio-house/cad/) · [外轮廓参考](mac-mini-studio-house/reference/)

当前 STEP 是机械校核版，不是生产版。下排母座直焊，上排三口共用转接小板与软排线；实际连接仍待定型。[接口与布线限制](host-assembly/E1S-CONNECTION.md)。
