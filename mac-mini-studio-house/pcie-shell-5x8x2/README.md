# PCIe Switch 2: 5 × 8 × 2 英寸外壳
- 外尺寸：203.2 × 127.0 × 50.8 mm（含独立底板）；X 为 8 英寸长边。
- 顶板、侧壁和底板均为 2 mm；中央可用包络 199.2 × 123.0 × 46.8 mm，四角随 G4 曲线收窄。
- 四角沿用 Mac mini 原有 G4 样条，未缩放，只拉长长边的直线段。侧壁使用原模型的 2 mm 法向偏移曲线。
- STEP 分为上壳、底板、双实体装配。底板与上壳在 Z=2 mm 处相接。
- 纯轮廓样件，无 USB-C / 电源接口孔、固定件或公差补偿；不作为已完成的装配/加工图。
- 上游：isarmg/mac-mini-studio-house @ 6132a22afc4c2fc721ca7b3db7d31379c3c15c55。
- 在父目录运行 `python build_pcie_shell.py` 复算；`validation.json` 保存 STEP 回读证据。
