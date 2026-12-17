# E1.S 母座到主板：下排直焊，上排转接小板

本次保留两层 SSD 在主板同一侧、上排母座在 -X 下排在 +X 的布局，不发布夹心式主板。六个盘位不再共用一种连接结构。

| 位置 | 要求 | 当前结果 |
|---|---|---|
| 下排 3 盘 | 1C 母座直接焊在主板，不用转接板或排线 | 原卡边中心高出板顶 10.8 mm，普通 4.05 mm 直焊母座无法对位；高款母座与下盘独立做适配 |
| 上排 3 盘 | 三个 1C 母座装在一块小板，软排线回主板 | 已校核一块 91 × 6.05 × 0.8 mm 的小板包络及三条 0.8 × 7 mm 走线空间；母座实际配合、软线弯折和端接未定版 |

## 上排空间模型

[小板与三条软排线空间 STEP](cad/reference/upper-board-and-flex-space.stp) · [单独小板](cad/reference/upper-three-receptacle-board-space.stp) · [校核](reports/upper-board-flex-space.json) · [源文件](source/upper_daughterboard_space.py)

逐件对照当期整机的 50 个实体；小板及三条预留通道无实体干涉，通道两端到达小板外表面和主板上表面。这是空间设计，不是已布线小板。实际小板轮廓还需复核三个母座挂脚、紧固与拔插力。垂直 SMT 1C 可核对 [Amphenol ME6G05610101011](https://www.amphenol-cs.com/product/me6g05610101011.html)，不以非官方外形冒充选定料号。软排线的 PCIe、盘供电、参考时钟、复位和边带必须回到同一主板；阻抗、屏蔽、弯折寿命与端接另验。

## 下排直焊

标准低座参考 [SNIA SFF-TA-1002](https://members.snia.org/document/dl/27231#page=35) 和 [Amphenol 4.05 mm 座高](https://www.amphenol-cs.com/product/me1005610201041.html)。较高的 Gen4 1C 直焊候选为 [Amphenol ME1005610211081](https://www.amphenol-cs.com/product/me1005610211081.html)，标称 7.05 mm；实际卡边中心、焊脚平面、压合深度与避让则以厂图为准。保留主板后置 USB-C 对位，不用转接板迁就下排。

先前六条全用扁平线束的研究不再作为现行接口结构。整机 STEP 现为上一次机械校核基线，未将本页空间研究冒称完整装配；待实际母座与软排线验证通过再替换。

[下排直焊空间研究 STEP](cad/reference/lower-direct-solder-space-study.stp) · [校核](reports/lower-direct-fit-space.json) · [生成源码](source/lower_direct_fit_space.py)

以 7.05 mm 暂代卡边中心做尺寸试算，下排盘下移 3.75 mm、向内移 1.60 mm，CPU 共用均热板下移 3.75 mm，并在厂商设计的外形中给三个母座留避让。三块 SSD 与现有外壳无干涉。两端母座的外形投影仍各有约 2.17 mm² 超出现有 PCB 圆角边界，不能凭总体尺寸断定焊脚是否落板；实际含针焊接位、插卡接触及 CPU 热接触尚未确认。此处是独立的空间研究，不在主装配中。均热板避空是厂商定制外形要求，不是对已封装均热板铣槽的做法。
