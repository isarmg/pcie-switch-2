# E1.S 母座到主板：下排直焊，上排转接小板

本次保留两层 SSD 在主板同一侧、上排母座在 -X 下排在 +X 的布局，不发布夹心式主板。六个盘位不再共用一种连接结构。

| 位置 | 要求 | 当前结果 |
|---|---|---|
| 下排 3 盘 | 1C 母座直接焊在主板，不用转接板或排线 | 原卡边中心高出板顶 10.8 mm，普通 4.05 mm 直焊母座无法对位；高款母座与下盘独立做适配 |
| 上排 3 盘 | 三个 1C 母座装在一块小板，软排线回主板 | 已校核一块 91 × 6.05 × 0.8 mm 的小板、三条 C 形软板路径及两端按压式 BTB 子母座包络；实际料号和电气未定版 |

## 上排：C 形软排线与按压子母座

[上排小板、子母座包络及 C 形软板 STEP](cad/reference/upper-c-flex-btb-space.stp) · [侧向示意](cad/reference/upper-c-flex-btb-section.svg) · [校核](reports/upper-c-flex-btb-check.json) · [生成源码](source/upper_btb_c_loop.py)

软排线两端为子座，小板和主板各为母座，垂直于各自的板面按压扣合，不是翻盖 ZIF。机械尺寸参考 [Hirose BK35](https://www.hirose.com/en/product/series/BK35)：30 个信号触点、4 个电源触点、0.60 mm 对插高度；其产品页给出的传输能力不等于 Storage Mini 的整条 PCIe Gen5 通道已验证。主板端、上小板端各三个配对包络；两端软板展宽至 9 mm，中段 7 mm，厚 0.15 mm 仅作空间检查。下弯中心线半径 1.65 mm，出线先顺小板外侧下行，再转回主板。

三条连续曲线、两端共六处配对和上层小板，对当期整机 50 个实体查相交均无实体重叠；通过微量方向探针复查两端对接面。软板针脚、电源电流、弯折半径与许用叠层、扣合后固定与维修空间仍需核定；不把厂商系列速率当作已通过 PCIe 测试。

## 下排直焊

[开盖预装候选](LOWER-E1S-OPEN-TOP-ASSEMBLY.md)：保留原 10.8 mm 卡边中心和下排直焊，先在壳外沿轴逐盘预插，再从上方放入下层总成，中间均热板和上排后装。现有 17 件模型的 30 mm 壳内竖直包络无交叠；真母座、线束与受力未验证，不是生产装配放行。

[实物厂图与现版 STEP 复算](LOWER-E1S-HEIGHT-AUDIT.md)：所核现货仍不能满足原插卡高度；三个高度的固定轴横插试算均发现原壳干涉。该检查不修改整机 STEP 或下排直焊要求。

标准低座参考 [SNIA SFF-TA-1002](https://members.snia.org/document/dl/27231#page=35) 和 [Amphenol 4.05 mm 座高](https://www.amphenol-cs.com/product/me1005610201041.html)。较高的 Gen4 1C 直焊候选为 [Amphenol ME1005610211081](https://www.amphenol-cs.com/product/me1005610211081.html)。其 **7.05 mm 是壳体顶高，实际卡边中心是 5.045 mm**（[厂图尺寸和上排电源压降校核](E1S-IO-QUALIFICATION.md)）。保留主板后置 USB-C 对位，不用转接板迁就下排。

先前六条全用扁平线束的研究不再作为现行接口结构。整机 STEP 现为上一次机械校核基线，未将本页空间研究冒称完整装配；待实际母座与软排线验证通过再替换。

[下排直焊空间研究 STEP](cad/reference/lower-direct-solder-space-study.stp) · [校核](reports/lower-direct-fit-space.json) · [生成源码](source/lower_direct_fit_space.py)

**下面是按 7.05 mm 暂代卡边中心的旧空间试算，已被厂图卡高推翻，不能用于布线出图。**旧试算中，下排盘下移 3.75 mm、向内移 1.60 mm，CPU 共用均热板下移 3.75 mm，并在厂商设计的外形中给三个母座留避让。三块 SSD 与现有外壳无干涉。两端母座的外形投影仍各有约 2.17 mm² 超出现有 PCB 圆角边界，不能凭总体尺寸断定焊脚是否落板；实际含针焊接位、插卡接触及 CPU 热接触尚未确认。此处是独立的空间研究，不在主装配中。均热板避空是厂商定制外形要求，不是对已封装均热板铣槽的做法。
