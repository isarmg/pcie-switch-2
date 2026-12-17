# Storage Mini 电池固定支架

[支架 STEP](storage-mini-battery-holder.stp) · [装壳验配 STEP](storage-mini-battery-holder-fit.stp)

- 8 节 18650 排布不变。每节用一块上托片和一块相对的下托片定位；每片圆弧为 29°，沿电芯轴向连续承托 60.2 mm；65.2 mm 电芯的两端各留 2.5 mm，不形成完整套筒。直筋限横向，两端挡肩限轴向。
- 支架沿原 G4 壳内轮廓，高 18.6 mm，对应原 19 mm 电池舱。无卡扣或螺丝孔。现行 2 mm 外壳下，托架位置不变，至侧壁的名义单边间隙为 1.4 mm；未新增壳体锁固件。两半装配后的连接方式留给用户。
- 四角保护板继续由同一支架定位；当前使用 13 × 10 × 1.6 mm 的板框占位。端部留空用于端子和走线；此处不承担径向定位。

验证：16 段轴向连续校核、[整机 STEP 重新打开后的实体相交检查](flat-housing-check.json)、8 节电芯×6 个平移限位探针、四片保护板×6 个限位探针；STEP 重开。均为 CAD 几何校核，实物强度、装配公差和电芯绝缘尚待样件验证。

复算：`python battery_cradle_contour.py --out /path/to/cad`。
