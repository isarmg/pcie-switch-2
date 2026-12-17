# Storage Mini · 386H 主板

这里放当前 386H 六盘主板的可编辑 KiCad 文件、电气设计和验证脚本。外壳和整机装配不在此目录。

- [主板机械 PCB](PD6-386H-host-mechanical.kicad_pcb)：板框及器件包络，无生产封装、焊盘、布线。
- [六盘 E1.S 接口原理图](PD6-386H-Storage-Media.kicad_sch) · [386H / 96 GB 设计边界](PTL386H.md)
- [L1 12 V 保护](PD6-L1-12V-eFuse.kicad_sch) · [L1 复位](PD6-L1-PERST.kicad_sch)
- [48 V EPR 输入保护](epr_front/PD6-EPR-48V-eFuse.kicad_sch) · [EPR eFuse 实际布线验证板](epr_front/coupon/README.md) · [母线防反灌分图](epr_front/reverse_block/README.md) · [整机供电策略](PD6-EPR-240W-QUALIFICATION.md)

- [CPU / 内存附近的供电、返回与低速交接布线](host_power/vrm_handoff/README.md)：只拉到电源区旁，不放芯片焊盘；CPU 与内存为禁布占位。
- [LFP 电流测量滤波验证板](host_power/lfp_sense_coupon/README.md) · [六盘接入校核](../host-assembly/E1S-IO-QUALIFICATION.md) · [底座和主机热仿真](../cooling-dock/DOCK-HOST-COUPLED-SIM.md)

整板原理图和 PCB 布线未完成。继续完成整机时，以分区原理图和实测校核为准，不使用上述验证板作为量产文件。整机机械设计见 [主机装配](../host-assembly/README.md)。

[KiCad 裸板 STEP](cad/storage-mini-kicad-bare-board.stp) 直接导出自现有机械 PCB，仅供核对板形；无贴装件。复算：`kicad-cli pcb export step --board-only --user-origin 90x85mm --output storage-mini-kicad-bare-board.stp PD6-386H-host-mechanical.kicad_pcb`。
