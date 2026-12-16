# 386H 六盘存储主机 · 5 × 5 × 2 英寸

当前设计为 **Core Ultra 9 386H、板载 96 GB LPDDR5X、单主板直连六个 E1.S**。CPU 维持 50 W 封装功耗目标，不装 PEX88096 或其他 PCIe 交换芯片。较旧的 265H 和 2 mm 壳资料仅保留作历史参考，不能用于本版下单。

| 项目 | 当前设计 |
|---|---|
| 主板 | G4 内轮廓，最大 119 × 119 mm；1.6 mm PCB 仅为机械占位 |
| 盘位 | Gen5 ×2 四盘、Gen4 ×4 两盘；20 条根端口资源，目标实际链宽合计 16 条。详见[平台与盘位分配](engineering/PTL386H.md) |
| 板载内存 | 四颗 192 Gbit ×32、315 球 ODP，八个 ×16 子通道，两 Rank。按 Intel 96 GB 配置预留，未锁定内存料号 |
| 后置 USB-C | 同一块主板直焊两个竖口，取消 USB 线束、托架和独立螺丝固定；左数据目标 TB4，右 PD 3.1 EPR 输入目标 240 W。见[后壁与接口](engineering/REAR-USB-C.md) |
| 外壳 | 外形 127 × 127 × 50.8 mm，不改 G4 圆角；侧壁、顶、底名义 3 mm，内腔最大 121 × 121 × 44.8 mm |
| 铜与盘组 | 铜件 G4 外接 120.5 × 120.5 mm；上下各 2 mm 铜盖，中间一体铜芯。每盘 6.0 mm，18 mm 仅为无公差、无导热绝缘层的叠高 |
| 底舱 | 仅电池和保护板；[100 Wh 是目标](engineering/BATTERY-BAY.md)，未确定电池 |

## 复现当前机械包络

在本目录执行：

```sh
cd engineering
python -B -m unittest -v test_ptl386h_contract test_budget
python -B full_contour.py --out ./pd6-386h-out
python -B battery_bay.py --out ./pd6-386h-out
```

生成主板机械轮廓、后壁、铜芯、接口和带底舱占位的整机 STEP。[壳与接口](engineering/rear-usbc-check.json)、[主板放置](engineering/host-placement-check.json)和[底舱](engineering/battery-bay-check.json)均是机械报告；不是已布线的 KiCad 主板。386H BGA、96 GB 颗粒、固件训练、电源、信号完整性和装配公差尚未完成，**不可投产**。早期 265H [设计快照](https://github.com/isarmg/pcie-switch-2/tree/01cd863ee6c50c676e32abf2b3c63e248e70fc0e/mac-mini-studio-house/pcie-shell-5x5x2-pd6)不改作 386H 的球图、焊盘和接线。
