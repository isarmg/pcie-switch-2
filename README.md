# Storage Mini

**Storage Mini** 是一台 5 × 5 × 2 英寸、六盘 E1.S 的独立存储主机。老 PCIe Switch 设计与原文件路径作为历史参考保留。

| 当前项目 | 设计基线 |
| --- | --- |
| 主机 | 127 × 127 × 50.8 mm，3 mm G4 圆角外壳；Core Ultra 9 386H、板载 96 GB 目标，CPU 50 W 上限 |
| 存储 | 六块 E1.S，单主板直连，无 PEX88096；上游资源、精确球位和通道配置仍需平台验证 |
| 供电 | USB‑C PD 3.1 EPR 48 V / 5 A 额定；八节 18650 的 19 mm 电池舱，支持备用、补峰和动态分配快充 |
| 主机热路 | 两块 2 mm 均热板，上层 SSD 周围为实心铜填充，SSD 面可朝下贴冷板 |
| 外置制冷供电底座 | 200 × 200 × 100 mm，200 W 冷量目标，明纬 LOP‑600‑48；底部进风，四个立面只在右侧开孔与安装双按钮 |

[现行设计入口](mac-mini-studio-house/pcie-shell-5x5x2-pd6/README.md) · [48 V 入口保护原理图](mac-mini-studio-house/pcie-shell-5x5x2-pd6/engineering/epr_front/PD6-EPR-48V-eFuse.kicad_sch) · [右侧底座风道](mac-mini-studio-house/pcie-shell-5x5x2-pd6/engineering/DOCK-RIGHT-SERVICE.md)

**状态：未达到可生产。** 已验证部分机械 STEP、功率策略、热敏感性和入口 eFuse 原理图。整板、关键器件资格、合规和实物台架未完成。

## 历史 PCIe Switch 工程

| 版本 | 规格 | KiCad 工程 | 最终 STEP |
| --- | --- | --- | --- |
| E1.S PEX88096 制造审查 | 100 × 46 mm，12 槽，间距 8 mm，×4 上行 / 48 下行 lane | [工程](outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46_Routed.kicad_pro) | [STEP](outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46.step) |
| E1.S RevW | 96 × 45 mm，12 槽，间距 8 mm | [工程](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.kicad_pro) | [STEP](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.step) |
| M.2 RevP | 120 × 45 mm，20 槽，间距 6 mm | [工程](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.kicad_pro) | [STEP](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.step) |

从 E1.S RevW 的 CPU/switch 面看，供电和雷电 USB-C 的中心分别距左板边 12 mm 和 24 mm，两口都位于板高中线（Y = 22.5 mm）。

100 × 46 mm 版采用实型号 PEX88096 和 Core Ultra 7 258V，已核对差分线端到端连通。制造审查仍有 499 项未连接，完整启动、供电和高速通道验证待完成。 [制造审查](outputs/E1S_PEX88096_Gen4/Compact_100x46/FAB_STATUS.md)

### 历史十二盘外壳

[5 × 5 × 2 英寸十二盘机械审核版本](mac-mini-studio-house/pcie-shell-5x5x2/README.md)

## 历史工程的检查与导出

在 Windows 上使用 KiCad 10。以下构建命令适用于 RevW 和 RevP。

```powershell
python scripts/build_latest.py --check
python scripts/build_latest.py --design all
```

检查会更新各工程的 `Reports/CURRENT_STATUS.json`、BOM 和引脚表。导出会更新项目中的 STEP 与底面预览，并在 `outputs/` 生成 `E1S_latest.zip` 和 `M2_latest.zip`。可用 `--kicad-bin` 指定 KiCad 的 bin 目录。

校验结果见 [E1.S 报告](outputs/PCIe_E1S_96x45_USB12mm_RevW/Reports/CURRENT_STATUS.json) 和 [M.2 报告](outputs/PCIe_AllM2_RevP/Reports/CURRENT_STATUS.json)。E1.S 和 M.2 目前分别有 97 个和 749 个未连通网络，均处于电气草案阶段。E1.S 的 PEX90064 球位为概念设计使用的虚构球位。

旧版工程可从 Git 历史查阅。历史脚本与设计评审记录随当前工程保留，其中部分路径指向历史提交中的文件。
