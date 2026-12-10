# 258V 启动 SPI 候选电路

[原理图核对](review/Host_Boot_Review.kicad_sch) · [铜箔核对](review/HOST_BOOT_CONNECTIVITY.json)

独立 100 × 46 mm 候选加入 28 个可追溯到原机点位的器件。U7351 为 Winbond W25Q256JWEIN，U7352 为符合原机 16 脚拓扑的 TMUX1574RSVR。复读 KiCad 后核对了 53 段实际铜箔和 91 个原理图端点。CPU 的 SPI0 CLK、SI、SO、CS#0、DQ2、DQ3 均有实际铜箔接到相应串接器件。所有已放置端点的同名网络各自连通。初次候选回读还确认原有 PCIe 17 段上行、144 段下行和雷电 4 共 20 段差分连接。 [TI TMUX1574RSVR](https://www.ti.com/product/TMUX1574/part-details/TMUX1574RSVR) · [Winbond W25Q256JW 技术资料](https://www.winbond.com/hq/support/documentation/downloadV2022.jsp?__locale=en&xmlPath=/support/resources/.content/item/DA00-W25Q256JW.html&level=1)

JP7355、JP7356、JP7357 保留原机装配选择的开路焊盘。Q7353、Q7354 的焊盘和控制、数据网络已按点位恢复，实际订购料号与装配状态待核。闪存和控制电路保留 `+1.8VA_EC`、`+3VA`、`+5VSUS` 三个独立待机电源接口，EC 启动信号和平台复位仍需连接其来源。开路选件、PMIC 配置、待机供电及 EFI 启动固件会影响整机是否可启动。

U7352 的低有效使能接地。源板的 EC A13 输出 `PM_RSMRST#` 经 R7358 接到 U7352 的 SEL，低电平将闪存的四路切到 EC，高电平将四路切到 CPU。CPU E13 使用独立的 `PM_RSMRST#_PCH`，该网在源板经 Q5861 等器件形成，需单独恢复其上电时序。 [TI TMUX1574 数据表第 8.4–8.5 节](https://www.ti.com/lit/ds/symlink/tmux1574.pdf)

## 制造发布仍需的资料

- 适合这块板的完整 32 MiB SPI 映像、有效平台配置及 ITE IT51368VG‑512/DW EC 固件。已检查当前工程、下载目录、桌面方案资料、原 CAD 附件目录及 93 个 ZIP 档的文件索引，未找到可核对的对应映像或配置。ASUS 官方下载是原机 EZ Flash 更新包。Intel FSP 与 TianoCore 公共项目中未找到本板可直接使用的 Lunar Lake 启动项目。 [ASUS 支持](https://www.asus.com/us/supportonly/ux5406sa/helpdesk_bios/) · [Intel FSP](https://github.com/intel/FSP) · [TianoCore 平台包](https://github.com/tianocore/edk2-platforms)
- 四颗 PMIC 的完整 RAA225019 资料 **R16DS0239EU0200** 和原板 I²C／SVID／OTP 初始化参数。Renesas 页面将完整数据表标为登录下载。公开时序说明要求在拉高 VR_EN 前完成并确认 I²C 写入。芯片公开工作范围为 2.7–4.5 V，定制电源输入仍需按产品负载和时序实现。 [Renesas 文档入口](https://www.renesas.com/en/products/raa225019?tab=documentation) · [Renesas I²C 时序](https://www.renesas.com/en/document/apn/r16an0054eu-raa225019-i2c-sequence-and-timing-guidelines)
- Intel 附件的 2,833 个球位和 16 项电压范围已核对。整机还需对照平台电源设计指南、每轨的启动和负载条件、实际 EC 复位与电源良好时序，以及 CPU 的低温焊接工艺。 [Intel 球位与电气表所在 PDF](https://cdrdv2-public.intel.com/829568/829568-004.pdf)

## 原机 PMIC 配置电阻

GenCAD 中四组 J2、J3、J4 各经独立电阻焊位接地。电阻值来自原器件字段，I²C 地址与寄存器配置须用完整数据表确认。

| 原机位号 | PROG1 / J2 | PROG2 / J3 | PROG3 / J4 |
| --- | --- | --- | --- |
| PU8001 | PR8015 13.7 kΩ | PR8016 2.74 kΩ | PR8017 器件字段为空 |
| PU8101 | PR8115 102 kΩ | PR8116 7.15 kΩ | PR8117 100 Ω |
| PU8201 | PR8215 5.49 kΩ | PR8216 59 kΩ | PR8217 68.1 kΩ |
| PU8301 | PR8315 28 kΩ | PR8316 100 Ω | PR8317 11.5 kΩ |
