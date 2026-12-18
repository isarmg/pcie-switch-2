# 三路上排电源软排线：装配空间与压合方向

[STEP 候选](cad/fit-studies/storage-mini-upper-power-flex-study.stp) · [复算数据](reports/upper-power-flex-route.json)

三条独立 C 弯电源软排线（每盘一条），与原三条信号软排线并行，
不占电池上方。主机 STEP、上排信号线、三口小板位置和下排直焊约束
未改。CAD 候选为独立装配件，坐标与现版主机共用。其内容是小板
包络、3 条软板、6 个对插包络和 6 个背衬，非实物器件 CAD。

- 软板走线区宽 4.50 mm，厚度按 0.16 mm 建模，下转中心半径 1.65 mm，
  端区最大模型宽 4.92 mm。三处电源端中心 Y 为 −24.8 / +7.5 / +24.8 mm。
  现版 50 个主机实体、原信号件、上排小板与新增其他电源分路均参与检查。
- 薄排线本体与其他零件无干涉，距侧壁最小 0.460 mm、距顶板 2.400 mm。
  加上试算的 0.30 mm 补强加 0.02 mm 胶后，上端对侧壁最小 0.290 mm。
  假设排线位置各轴 ±0.10 mm、相邻包络另预留 0.10 mm，
  三轴最坏方向扣减后仅余 0.017 mm。这是示例误差预算而非供应商公差，
  尚不足以放行装配。
- 小板端压合方向为从侧壁向内（+X），不是从上盖方向。自上端对插包络外缘向侧壁
  的 0.68 mm 连续直线包络名义余 0.090 mm；0.78 mm 已碰壳，
  1.00 mm 穿入侧壁约 2.94 mm³。0.68 mm **不是**剩余工具空间，其内含软板
  和背衬的 0.48 mm；且其余量经误差预算已经为负。主板端
  自上向下（−Z）的 2 mm 直通包络不干涉，最小 0.54 mm。
  以上几何包络不代表真实插件行程或操作工具净空。

Hirose 的 [BM25 原厂指南 ATAD-H1018-00](https://www.hirose.com/en/product/document?clcode=CL0677-1201-2-51&documentid=0001443196&documenttype=Guideline&lang=en&productname=BM25-4P%2F2-V%2851%29&series=BM25)
§3–4 要求与实际 FPC 刚度一起验证插合。附带温升试验用的是 35 µm 铜、
更宽的走线和 7 × 11 × 0.3 mm 补强件；不是本项目的窄 FPC 或短补强件，
不能沿用原厂温升数据作为放行。1.65 mm 均为模型弯曲半径，板厂材料和叠层
还需确认，铜线亦未生成 Gerber。

**决定：不依赖装壳后从侧面压插。** 在壳外给上排小板压合，再核对组件从开口
下装及基板端压合的全过程（包括信号 FPC、夹具、弯曲与端部支撑）。仍须
校验连接器本体、公差、供电瞬态与回流故障，以及上排 Gen5 信号链路；
上一轮的盘侧静态电压是估算，不是本轮的硬件结果。

复算（CadQuery 2.7）：
```sh
python host-assembly/source/upper_power_flex_route.py \
  host-assembly/cad/assemblies/storage-mini-upright.stp \
  --candidate-step storage-mini-upper-power-flex-study.stp
```
