# 258V 启动和主机供电核对

`HOST_BOOT_PINS.json` 从原点位提取 1,465 个 CPU 端点及 35 个启动、供电器件的原始网络。器件标识有冲突的字段同时保留，以实物丝印和正式封装图确认后进入 BOM。

已从 Intel 数据表 PDF 中读取随附球位和电气工作簿。`INTEL_258V_AUDIT.json` 核对了 2,833 个球号和 30 个本项目使用的信号。在坐标系转换后，原点位封装与 Intel 的最大坐标差约 **0.00018 mm**。焊盘几何与装配工艺仍须按 Intel 制造资料确认。 [Intel 829568‑004，内含球位与电气表](https://cdrdv2-public.intel.com/829568/829568-004.pdf)

## 启动 SPI 和 EC

| 原位号 | 核对结果 |
| --- | --- |
| U2801 | 16 针 SPI 复用器。四组信号与 TI TMUX1574RSVR 的 UQFN 引脚逐项匹配。13 脚接地，14 脚为 `+3VA`，15 脚经 R2831 接 `PM_RSMRST#`。料号推断仍需核对丝印。 |
| U2802 | Winbond W25Q256JWEIN，256 Mbit，8 × 6 mm WSON8，供电 1.7–1.95 V，原网 `+1.8VA_EC`。数据、时钟和片选通过复用器连接 CPU 与 EC，DQ2、DQ3 经 Q2803 及对应上拉。 |
| U3001 | ITE IT51368VG‑512/DW，128 个实际球位。通过原机 eSPI CLK/D0–D3、片选和复位网络与 CPU 连接。 |

源文档可支持复用器、串联电阻、DQ2/DQ3 门控和 EC 接线的恢复。定制板仍需可烧录的板级 BIOS／SPI 映像、适配设计的 ITE EC 固件及 eSPI 初始化配置，以及 `PM_RSMRST#`、休眠、上电电源良好信号的时序。ASUS 公开支持入口提供用于原机的 EZ Flash 更新包，定制板的 SPI 完整映像、EC 和启动设置须另行确认。 [TI TMUX1574RSVR](https://www.ti.com/product/TMUX1574/part-details/TMUX1574RSVR) · [Winbond W25Q-JW 选型](https://winbond.com/export/sites/winbond/product-selection-guide/file/2025-Product-Selection-Guide-Winbond-Code-Storage-Flash-Memory.pdf#page=38) · [ASUS BIOS 支持](https://www.asus.com/us/supportonly/ux5406sa/helpdesk_bios/)

## CPU 电源

点位证实 PU9801/PU9802/PU9803 三颗 CP9314-CWR 均接原机 `AC_BAT_SYS` 和 `AC_BAT_SYS_PMIC`。后者接入四颗六相 PMIC 及 PU8402。定制 12 V 入口须满足 RAA225019 的 **2.7–4.5 V** 输入范围。电源转换拓扑、输入窗口、瞬态和电流裕量需按定制供电、实际负载及原机配置验证。 [Renesas RAA225019ERGBM#HA0](https://www.renesas.com/en/products/raa225019/part-details/raa225019ergbm-ha0)

四组 PMIC 的相位、SVID、I²C、EN、PG 和电压感测原网均已提取。调试还需以下资料。

- RAA225019 完整电气约束及四组 I²C 地址、OTP／寄存器初始化内容和 VR_EN 次序。PU8101 需要原机丝印或 BOM 确认料号。 [Renesas I²C 时序指南](https://www.renesas.com/en/document/apn/r16an0054eu-raa225019-i2c-sequence-and-timing-guidelines)
- Intel 平台电源表、核心和内存每轨的启停时序、瞬态及电源完整性要求。感测、复位和独立的边缘去耦网络应按原设计重建。 [Intel Core Ultra 200V 电源信号](https://edc.intel.com/content/www/us/en/secure/design/confidential/products/platforms/details/lunar-lake-mx/core-ultra-200v-series-processors-datasheet-volume-1-of-2/power-delivery/)
- 原装 CP9314/PU8402 的完整电路、丝印与关键启动实测，或经测量验证的 12 V 转换方案。整板启动还取决于 PCIe 交换芯片 SBR 和独立的端口 PD／重定时器配置。

Intel 电气表列出 CPU 球位的固定电源典型值。VNNAON 0.77 V、VNNAONLV 0.66 V、VCCPRIM_IO 1.25 V、VDDRIO 0.75 V、VDD2H 1.07 V、VDD2L 0.92 V、V1P8U_MEM 1.8 V。PCORE、ECORE、GT、SA 为 SVID 动态供电，其活跃电压上限为 1.52 V；实际供电须依据对应型号及负载工作点的电气要求。已核对 16 组公开电压行，原表还区分负载线、工作模式和瞬态。 [Intel 电气表所在数据表](https://cdrdv2-public.intel.com/829568/829568-004.pdf)

本页为原机启动电路核对。紧凑候选板仍需实现并验证 CPU 主电源与 BIOS／EC 电路。
