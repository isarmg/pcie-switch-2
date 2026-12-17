# Storage Mini · 386H 主板

这里放当前 386H 六盘主板的可编辑 KiCad 文件、电气设计和验证脚本。外壳和整机装配不在此目录。

- [主板机械 PCB](PD6-386H-host-mechanical.kicad_pcb)：板框及器件包络，无生产封装、焊盘、布线。
- [六盘 E1.S 接口原理图](PD6-386H-Storage-Media.kicad_sch) · [386H / 96 GB 设计边界](PTL386H.md)
- [L1 12 V 保护](PD6-L1-12V-eFuse.kicad_sch) · [L1 复位](PD6-L1-PERST.kicad_sch)
- [48 V EPR 输入保护](epr_front/PD6-EPR-48V-eFuse.kicad_sch) · [母线防反灌分图](epr_front/reverse_block/README.md) · [整机供电策略](PD6-EPR-240W-QUALIFICATION.md)

整板原理图和 PCB 布线未完成。CPU 球位与内存布线规则没有定版，不可投板。整机机械设计见 [主机装配](../host-assembly/README.md)。

[KiCad 裸板 STEP](cad/storage-mini-kicad-bare-board.stp) 直接导出自现有机械 PCB，仅供核对板形；无贴装件。复算：`kicad-cli pcb export step --board-only --user-origin 90x85mm --output storage-mini-kicad-bare-board.stp PD6-386H-host-mechanical.kicad_pcb`。
