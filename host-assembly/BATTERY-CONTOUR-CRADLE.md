# Storage Mini 电池支架

[支架 STEP](cad/parts/storage-mini-battery-holder.stp) · [装壳验配 STEP](cad/assemblies/storage-mini-battery-holder-fit.stp) · [整机正放 STEP](cad/assemblies/storage-mini-upright.stp) · [硬盘朝下 STEP](cad/assemblies/storage-mini-ssd-down.stp)

按 2 mm 外壳的内轮廓生成一整块材料，布尔减去 8 道 Ø19 mm 电芯圆柱槽、原端子通道及四角保护板槽，再在电芯轴线高度 Z13.50 mm 水平分成上下两件。不加独立托片、卡扣、螺孔或凸台。

支架高度范围为 Z4.20–22.80 mm，电芯原位不变。圆柱在主体截面自然贯通顶底，各开口约 3.88 mm，不向电芯上方或下方铺料。主体孔互不相交，局部最薄孔间材料 0.60 mm；在 B6/B7 附近仅保留必要的既有端子通道，局部有意连通。保护板槽验证了底托与横向限位，未验证向上止退，不拿元器件干涉当限位。

正放、硬盘朝下均按原分组重开，50 个实体，仅两块支架改变，其余 48 件位置、尺寸包络、体积不变（含电芯及保护板）。这是 CAD 几何复核，不替代实物装配、振动或绝缘测试。

[现行生成入口](README.md) · [支架几何校核](reports/battery-contour-check.json) · [整机逐件报告](reports/battery-host-replacement-check.json) · [STEP 校验值](reports/SHA256SUMS)
