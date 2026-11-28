# PCIe switch PCB 当前工程

| 版本 | 规格 | KiCad 工程 | 最终 STEP |
| --- | --- | --- | --- |
| E1.S RevW | 96 × 45 mm，12 槽，间距 8 mm | [工程](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.kicad_pro) | [STEP](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.step) |
| M.2 RevP | 120 × 45 mm，20 槽，间距 6 mm | [工程](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.kicad_pro) | [STEP](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.step) |

从 E1.S 的 CPU/switch 面看，供电和雷电 USB-C 的中心分别距左板边 12 mm 和 24 mm，两口都位于板高中线（Y = 22.5 mm）。

## 检查与导出

在 Windows 上使用 KiCad 10。每套工程都包含原理图、工程本地封装与符号以及三维模型。

```powershell
python scripts/build_latest.py --check
python scripts/build_latest.py --design all
```

检查会更新各工程的 `Reports/CURRENT_STATUS.json`、BOM 和引脚表。导出会更新项目中的 STEP 与底面预览，并在 `outputs/` 生成 `E1S_latest.zip` 和 `M2_latest.zip`。可用 `--kicad-bin` 指定 KiCad 的 bin 目录。

校验结果见 [E1.S 报告](outputs/PCIe_E1S_96x45_USB12mm_RevW/Reports/CURRENT_STATUS.json) 和 [M.2 报告](outputs/PCIe_AllM2_RevP/Reports/CURRENT_STATUS.json)。E1.S 和 M.2 目前分别有 97 个和 749 个未连通网络，均处于电气草案阶段。E1.S 的 PEX90064 球位为概念设计使用的虚构球位。

旧版工程可从 Git 历史查阅。历史脚本与设计评审记录随当前工程保留，其中部分路径指向历史提交中的文件。
