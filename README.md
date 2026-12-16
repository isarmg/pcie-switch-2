# PCIe switch PCB 当前工程

| 版本 | 规格 | KiCad 工程 | 最终 STEP |
| --- | --- | --- | --- |
| E1.S PEX88096 制造审查 | 100 × 46 mm，12 槽，间距 8 mm，×4 上行 / 48 下行 lane | [工程](outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46_Routed.kicad_pro) | [STEP](outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46.step) |
| E1.S RevW | 96 × 45 mm，12 槽，间距 8 mm | [工程](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.kicad_pro) | [STEP](outputs/PCIe_E1S_96x45_USB12mm_RevW/Main_12E1S/Main_12E1S.step) |
| M.2 RevP | 120 × 45 mm，20 槽，间距 6 mm | [工程](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.kicad_pro) | [STEP](outputs/PCIe_AllM2_RevP/Main_20M2/Main_20M2.step) |

从 E1.S RevW 的 CPU/switch 面看，供电和雷电 USB-C 的中心分别距左板边 12 mm 和 24 mm，两口都位于板高中线（Y = 22.5 mm）。

100 × 46 mm 版采用实型号 PEX88096 和 Core Ultra 7 258V，已核对差分线端到端连通。制造审查仍有 499 项未连接，完整启动、供电和高速通道验证待完成。 [制造审查](outputs/E1S_PEX88096_Gen4/Compact_100x46/FAB_STATUS.md)

## 当前装配目标：5 × 5 × 2 英寸 / 12 × E1.S

外包络 127 × 127 × 50.8 mm，侧壁、顶板和底板名义 2 mm；以 100 × 46 mm PEX88096 板为机械审核基线。旧 5 × 8 × 2 英寸不是当前版本。外壳 STEP 可复算并通过回读；含母座插合的现有 12 盘包络最优仍有约 0.40 mm 干涉，未通过整机装配，也不是可投板版本。[模型生成与装配复算](mac-mini-studio-house/pcie-shell-5x5x2/README.md)

## 六盘 PD 小机箱（独立方案）

同一 5×5×2 英寸机箱内改作 6×E1.S（3 列×2 层），USB-PD 3.1 EPR 240 W 输入，PD 接收与 DC-DC 集成到主板，底层只放短时备用电池和保护板。主方案改用 28 通道 Core Ultra 5 225H，CPU 封装限 50 W，去掉外部 PCIe 交换芯片，六盘规划各走独立 ×4。新主板双面包络目标 8.5 mm；三片 2 mm 铜板和两层盘合计 18 mm。已通过静态 STEP 包络与重开；尚未选定电源及电池、完成 PCB 或实测功耗。[装配与功率预算](mac-mini-studio-house/pcie-shell-5x5x2-pd6/README.md)

## 检查与导出

在 Windows 上使用 KiCad 10。以下构建命令适用于 RevW 和 RevP。

```powershell
python scripts/build_latest.py --check
python scripts/build_latest.py --design all
```

检查会更新各工程的 `Reports/CURRENT_STATUS.json`、BOM 和引脚表。导出会更新项目中的 STEP 与底面预览，并在 `outputs/` 生成 `E1S_latest.zip` 和 `M2_latest.zip`。可用 `--kicad-bin` 指定 KiCad 的 bin 目录。

校验结果见 [E1.S 报告](outputs/PCIe_E1S_96x45_USB12mm_RevW/Reports/CURRENT_STATUS.json) 和 [M.2 报告](outputs/PCIe_AllM2_RevP/Reports/CURRENT_STATUS.json)。E1.S 和 M.2 目前分别有 97 个和 749 个未连通网络，均处于电气草案阶段。E1.S 的 PEX90064 球位为概念设计使用的虚构球位。

旧版工程可从 Git 历史查阅。历史脚本与设计评审记录随当前工程保留，其中部分路径指向历史提交中的文件。
