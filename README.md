# Storage Mini

Storage Mini 是 127 × 127 × 50.8 mm 的六盘 E1.S 存储主机，配独立制冷供电底座。

- **主机**：Core Ultra 9 386H、板载 96 GB 目标、CPU 50 W 功耗上限；六盘直连，不使用外置 PCIe 交换芯片。3 mm G4 圆角外壳，两块 2 mm 均热板、上层 SSD 周围实心铜填充，19 mm 电池舱容纳八节 18650 候选。
- **供电**：USB‑C PD 3.1 EPR 48 V / 5 A，240 W 是端口额定值；电池承担备用、按需补峰和动态限功率充电。
- **底座**：200 × 200 × 100 mm，明纬 LOP‑600‑48，200 W 制冷目标。底部隐蔽进风，四个立面只在右侧开孔，右侧含排风、AC、USB‑C 和两个按钮。

[主机现行工程](mac-mini-studio-house/pcie-shell-5x5x2-pd6/README.md) · [供电与保护](mac-mini-studio-house/pcie-shell-5x5x2-pd6/engineering/PD6-EPR-240W-QUALIFICATION.md) · [底座右侧风道](mac-mini-studio-house/pcie-shell-5x5x2-pd6/engineering/DOCK-RIGHT-SERVICE.md) · [Mac mini / Studio 外形生成项目](mac-mini-studio-house/README.md)

[外形项目的 Release 原始文件](mac-mini-studio-house/release-files/v2.0.0-beta.2/CONTENTS.md) 已解包入库，可以直接查看或下载，不需要再下 ZIP。

整板、真实器件接口、台架及合规验证未完成，尚未达到可生产。旧版 PCIe Switch 工程只保留在 Git 历史。
