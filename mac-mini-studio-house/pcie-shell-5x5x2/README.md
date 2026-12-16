# 5 × 5 × 2 英寸 / 12 × E1.S（当前设计基线）

- 外包络 **127 × 127 × 50.8 mm**，Mac mini 原比例 G4 外轮廓；侧壁按法向向内偏移 2 mm，顶、底各 2 mm。
- 基线为现有 [100 × 46 mm PEX88096 板](../../outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46_Routed.kicad_pro)的 12 个 E1.S 槽，8 mm 间距。5.9 mm 是本轮 SSD 包络假设，不将此前带壳 SSD 的尺寸混进来。5 × 8 × 2 英寸版保留历史参考，不是当前目标。
- [外壳 STEP 回读记录](validation.json)和[装配包络记录](fit-validation.json)分开。外壳两件可生成并重开；**现有主板、母座和盘不能据此判定装得下，未到生产版。**

## 卡在哪里

装配核对读取 455 个 STEP 实体和 12 个母座位置。按 [SNIA E1.S 尺寸](https://members.snia.org/document/dl/26956#page=13)及当前采用的 [Samtec HSEC6-DV 插合图](https://suddendocs.samtec.com/prints/hsec6%20mated%20document-mkt.pdf)名义尺寸，板正面至薄版盘头按 114.66 mm。HSEC6 包络和供应商料号并未完成实物选型校核。

| 放置条件 | 前侧最外盘角余量 | 后侧零件余量 |
| --- | ---: | ---: |
| 两口框末端齐外壳最后方参考平面 | −0.55 mm | +0.10 mm |
| 两口向里退至较外侧端口附近的原曲面 | −0.86 mm | +0.42 mm |

允许横向中心附近 ±4 mm，并允许前后平移后，前后余量之和最优仍约 **−0.40 mm**；这是上下界无交集的量，不是建议去切掉 0.40 mm 壁厚。竖向仅有 **0.80 mm** 理论总余量。扫掠采用零件的局部矩形包络，未计量产公差、导轨、插拔行程和外部插头；两只 USB-C 框体只在碰撞模型中按穿壳处理，实际开孔未冻结。不能把正的局部零件余量当成整机公差通过。

保持 127 mm 外形和 12 盘的下一步是改板卡与外壳的接口，优先查证母座及 SSD 的实际 3D 尺寸，再调整最外盘的位置与背板支撑高度，重新模拟完整插拔。当前按原 8 mm 连接器间距出检查，不冒充重布线后的新主板。现有 PEX88096 为 Gen4；以下机械改动不等于实现 Gen6，高速升级路线另见 [PCIe 6.0](../../docs/PCIe6.md)。

## 复算

在 `mac-mini-studio-house/` 中安装 `requirements.txt` 所列依赖后运行：

```sh
python -B build_pcie_shell.py
python -B check_compact_fit.py
python -B build_pcie_shell.py --profile 5x8x2 --output /tmp/legacy-shell
```

第一条生成上壳、底板和双实体装配 STEP；原生 STEP 文件头含导出时间，故重复导出时尺寸和几何检查一致，字节哈希可能不同。已提供包中的哈希仅对应该次生成的文件。
