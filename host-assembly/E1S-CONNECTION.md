# E1.S 母座到主板

当前六盘母座是选型包络，尚无可直接装配的线束或已布线的主板端。不能用一个长方体或导线外观将它标为完成。

- 主板顶面 Z=26.8 mm，两层盘的卡边中心为 Z=37.6 / 45.6 mm，分别高出主板 10.8 / 18.8 mm。原候选 [Amphenol ME6G05610101011](https://www.amphenol-cs.com/product/me6g05610101011.html) 是 SMT 垂直贴片母座，不是线接母座。
- 实际 CAD 量得母座外侧到内壁约 2.178–2.270 mm。公开 [Serial Cables / WIPT 1C→MCIO 图纸](https://serialcables.com/vendor-media/studio_66b4e5fce16b77795091723134988.pdf?optionId=25&title=Drawings) 的线束直径为 7 mm，不能沿原侧隙通过。按旧方案测试 1.10 × 7.00 mm 条带，六条均撞下层均热板，上层盘的三条还撞中间均热板。
- [Amphenol 1C 线束系列](https://www.amphenol-cs.com/product-series/edsff-e1-e3-high-speed.html) 和 [JPC 56-pin 线接母座](https://www.jpcco.com/lang/en/product/find/EDSFF_1C_56_Pin_Receptacle_Cable__SFF-TA-1002_) 是询图候选。不能默认公开线束能满足无小板要求；厂例的电源和边带可能另走小板。

继续按无转接小板的约束，优先验证超薄侧出或向内改道：同一主板上落高速线、盘电源和边带；先取得带尺寸的连接器及线束、真实弯曲半径和端接参考，再冻结均热板避让与主板端。未完成信号完整性、热与机械验证前不列入采购定版。

## 已验证的空间通道

在当前带双面 SSD 器件和一体层间铜件的整机上，六条 0.8 × 7 mm 的薄带通道可绕过均热板外缘，包络两端分别到达现有母座基准面和主板预留位置。逐条对照整机 50 个实体查相交，未发现正体积干涉。此文件单独放在参考目录，未把它装进整机或标作可用线束。没有验证转弯半径、固定、应力释放、真实端接或 PCIe 性能。

[六条通道 STEP](cad/reference/e1s-flat-cable-clearance-study.stp) · [校核数据](reports/e1s-cable-reserve-check.json) · [生成源码](source/e1s_cable_reserve.py)
