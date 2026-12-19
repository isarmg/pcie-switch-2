# Storage Mini：上排排线下装与主板端压合

[压合干涉剖切 STEP](cad/fit-studies/storage-mini-upper-press-access.stp) · [六路压合数据](reports/upper-press-access.json) · [动态干涉证据](reports/upper-motion-witnesses.json) · [两端预接下装数据](reports/upper-bench-shell.json)

以原 50 体主机 STEP 和 16 体供电排线候选 STEP 的锁定哈希为基线。2 mm 外壳、下排直焊和上排小板位置不变。以下都是模型装配检查，不是实物连接器、公差或电气放行。

## 两条被证伪的装法

1. **上排母座留在壳里，只把预接小板和排线往下放：会撞。** 例如 1 号信号软板在距最终位置上方 18 mm 时，与 1 号上排 E1.S 母座包络交叠 4.215 mm³；1 号供电软板同位置也交叠 2.68032 mm³。距最后位置上方 10 mm 时，1 号信号软板与下排 SSD 的交叠为 2.349 mm³。用当前实体做布尔交集，不是看包围盒或只看装好后的图。
2. **装入后从上开口伸直压具：六个主板端都被挡。** 仅取各压合位置本身的截面大小作直通柱；落点上方 2 mm 的局部空间均不碰，但从 50.8 mm 高的开口到落点会撞上下两层。下排 SSD 留到装完排线之后也不能按现模型简单直插：两个外侧盘从就位位置向外 2 mm 就碰侧壳；中间盘向外 3.30 mm 已碰电源排线。这些是指定位置的干涉证明，不能当真实 E1.S 接合行程。

| 1–3 号各路 | 主板端截面，mm | 从开口直下，每路与下排 SSD 交叠 mm³ | 每路与上排 E1.S 母座交叠 mm³ |
|---|---:|---:|---:|
| 三路信号 | 2.20 × 8.65 | 22.543630 | 118.366600 |
| 三路供电 | 2.60 × 4.92 | 14.367384 | 79.566240 |

软排线主板端若在小板固定后压合，负 Z 向进给必然改变两端的相对位置，不能把整条现有 C 弯刚移以代替变形验证。2 mm 指局部几何净空，不是连接器插入行程。供电补强已有示例，信号排线的真实背衬、粘接和限位还未加入。厂商 [BK35](https://www.hirose.com/en/product/series/BK35) / [BM25](https://www.hirose.com/en/product/series/BM25) 几何参考也不代表整条 PCIe Gen5 通道已合规。

## 候选：两块板在壳外预接，整体竖直下装

把大主板、上排小板、六条已连好两端的软排线及上下盘和散热栈作为一个共同移动的刚性装配包；电池包仍在壳底，上盖已取下。所有 51 个移动实体从最终位置上方 **31 mm** 连续下移到位。对每个实体用 OpenCascade 表面直线棱柱构造真实连续扫掠（跳过平面或解析曲面切向零体积），实际对 2 mm 壳做三维布尔；51 个实体没有正体积穿入。竖直电池包顶 22.8 mm、移动最低件 23.1 mm，全程有名义 0.30 mm 的垂向分隔。对失败方案则另留实际位置作干涉见证。

这只说明**已预接并被独立托住的模型**有下装路径，不是直接拿软排线悬吊主板。台架上应先分别托住两板、在盘架遮挡前压合六口，再设计可抽出的托架、定位导向和后置/电池线束支撑。要验证锁上盘架及铜件的实际顺序、托架退场、信号线补强件、连接器配合和实机装拆。最终到位还需应对侧壁紧处原试算约 0.017 mm 的余量；此次没有发制造版或改主机 STEP。

试验 STEP 是 1 号信号路压头被挡的局部剖切，8 个 CAD 实体，SHA-256 `40945283e62a565b9e4f4e2526d197179a0d921f2e7c30a95f5dd41fb8ce9ca6`；橙色半透明是直压路径，红色是该路径与两件遮挡物的实交集，不是机内新增零件。

## 复算

```sh
python source/upper_motion_witnesses.py cad/assemblies/storage-mini-upright.stp
python source/upper_press_access.py cad/assemblies/storage-mini-upright.stp --section-step /tmp/storage-mini-upper-press-access.stp
python source/upper_top_install.py cad/assemblies/storage-mini-upright.stp \
  cad/fit-studies/storage-mini-upper-power-flex-study.stp
PYTHONPATH=source python -m unittest -v test_upper_top_install
```
