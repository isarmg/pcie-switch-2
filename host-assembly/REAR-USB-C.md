# 后置双竖向 USB-C：单主板直接焊接

> **旧层叠参考。** 下文记录 3 mm 壳体、PCB 顶面 Z18.60 mm 的独立接口研究，不是现行 2 mm 外壳与电池装配。现行文件从[整机装配](README.md)打开；端口基准和母座图纸比较见[整机版校核](REAR-PORT-DATUM-V2.md)。

采用 [Mac mini 2024 后置端口](https://www.ifixit.com/News/104302/all-hail-the-return-of-upgradeable-storage-mac-mini-2024-teardown)的固定方式，而不是它可单独拆换的前置端口。两个母座由同一块主板焊接，不使用 USB 线束、独立托架、四颗旧 M2 固定孔或转接板；不复刻苹果连接器料号。

- 两口同在后壁，X = ±38.1 mm，中心距 **76.2 mm**；中心 Z = **25.4 mm**，开口长边沿 Z。名义开口宽 4.1 × 高 9.8 mm；插口端面比后壁名义外缘突出 0.7 mm。
- J1 左口目标为 TB4/USB4 数据；J2 右口目标为 USB PD 3.1 EPR 48 V/5 A。端口轴线须比 PCB 顶面高 6.8 mm，所画的是带开槽和一体下接区的占位，不含虚构针脚。[Amphenol 的 Upright 标准例](https://cdn.amphenol-cs.com/media/wysiwyg/files/documentation/customerpresentation/usb_type_c_connector_cable_productpresentation.pdf#page=9)只到 3.4 mm 中心高，不能拿来直接替本设计定型。须分别证明数据口速率、电源口额定值、板端焊盘／锚脚、整机插头间隙及实际插拔载荷。
- 3 mm 壳厚按内缩重建，保留 G4 外轮廓；两口的后壁孔用实体差集开出。铜件随新内轮廓重算，盘组保持正交和左右对齐，盘位 Y 统一为 −32.3 / 0 / +32.3 mm。六个 SSD、母座及通道占位独立保留，但台阶及角部变紧，不把名义不碰撞当作量产。
- [旧参考件机械回读](https://github.com/isarmg/storage-mini/blob/436685b16140cd2a5233afe9f16dba9884d6f45e/host-assembly/reports/rear-usbc-check.json)不包含实际电气焊接、接地、40 Gb/s 链路、EPR 或耐久测试。

[已核验的电源口尺寸反例](REAR-POWER-CANDIDATE.md)：Molex 228658-0003 在该旧层叠的开孔下缘会被遮挡，未入 BOM，J1/J2 仍保留原机械约束。
