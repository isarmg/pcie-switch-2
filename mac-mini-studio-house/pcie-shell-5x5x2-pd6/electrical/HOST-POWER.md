# PD6 六盘主板：265H 供电接口与上电验证

**状态：公开数据球位和数字时序规则已审计；尚无可投产 VR 原理图、实板上电波形或电池安全验证。**

## 证据

- [Intel 265H ARK](https://www.intel.com/content/www/us/en/products/sku/241750/intel-core-ultra-7-processor-265h-24m-cache-up-to-5-30-ghz/specifications.html)：28 W 基础功耗、20 W 最低保证功耗、115 W 最大睿频功耗。PD6 的 50 W 是项目封装功率政策，不是 Intel 官方上限，不可代替稳压器瞬态或各路电流上限。
- [公开 Intel Datasheet 842704 Rev.002](https://cdrdv2-public.intel.com/842704/842704-002.pdf)：名称为 PLT_PWROK Signal 的段落说明 PCIe 相关电源稳定至少 99 ms 后才可拉高 PLT_PWROK（文中明确是针对 PCIe 2.0 文义），信号不得毛刺，且 PLT_PWROK 低时 PLTRST# 异步进入复位；§12.9.2 表39给出 SVID 方向。当前只把这些变成断言和追溯源，不宣传它覆盖 SSD 的 PCIe Gen5 复位条款、模拟毛刺和异步反应延迟。
- 同 PDF 嵌入的 `842704-001_Electrical_Specification.xlsx`，`Power_Rail_DC_Specifications` K15/K16/K17/K25/K30：H 45W 6+8 类 VCCCORE 最大电气工作范围、176 A IccMAX、134 A IccMAX.App、TDC 引用平台功率图、DC loadline 1.9 mΩ；行 40–55 说明 SVID/IMVP9.2、测量点和适用限制。28 W 6+8 有多组不同电流条目，不依据 50 W 政策从中擅选较小 VR。芯片熔丝、启动档位、BIOS 策略及平台功率图必须对应到实际 CPU/ stepping。
- 同 PDF 嵌入的 `842704-001_Ballout.xlsx`：审计清单逐球提供供电、地、差分/单端反馈 sense，以及七个控制信号。只有 `VCCPRIM_1P8_FLTRA` 有实体球；即使电气表列出 `VCCPRIM_1P8_FLTRB`，也不能凭表名创造引脚。名称带 FLTR/RTC 不能被直接等同于恰好相似的电源网。

## 主板边界及净表待闭合项

1. 右侧竖直固定 USB-C → PD3.1 EPR 输入控制与插拔保护 → 独立电源路径及电流遥测 → 中间电源母线。48 V×5 A 是已协商 EPR 输入边界，不是各子系统可分配净额。协商/复位/限流或电源掉档时保持负载禁用或降载，避免 PD 一恢复就重启。
2. 同一主板上的 IMVP9.2/SVID 稳压区由中间母线派生。VCCCORE、VCCGT、VCCSA 及感测对按原表逐一标识；VDD2、主电压平面、RTC、滤波支路独立管理。稳压 IC 及输出去耦/感测 Kelvin 接点、地平面、遥测标定和启动预偏置必须按适用平台设计规范闭合，不从 Vcc 名猜外围连接。
3. 50 W 政策在 UEFI/固件负责落实；若要求持续和短时均不超过 50 W，分别配置封装持续和短时功率限值，并验证所有复位类型、SVID 通信失效、首次启动和固件恢复不能无保护上电。不能用热保护、操作系统工具或平均封装功率代替相电流、短路响应及瞬态验证。
4. 底层只有电池和保护板。100 Wh 是能量目标，不是电池峰值功率、体积或可用容量承诺；电池接管路径与 EPR 路径互锁，禁止倒灌。低温、欠压/过流、过温、运输及维护断开是独立的整机放行项。输入功率预算按 `48×5×路径最差效率 ≥ CPU输入+六盘功率/盘路效率+内存/USB/其他负载+同时充电` 校核，电池充电留在可用裕量之内。
5. 板上管理器须等核心电源无误及 PCIe 电源持续有效后才拉高 PLT_PWROK；任一路掉电，失效方向为低/保持复位。SYS_PWROK、RSMRST# 的先后和全部旁路条件尚未依据 OEM 设计资料冻结。脚本额外把 RSMRST# 为低时 PLT_PWROK 上升视为 PD6 的临时保守治理规则，**不是** Intel 已给出的通用 RSMRST# 时序。
6. 真正放行需同时有：平台资料（VR 规约/功率图/冷启动与睡眠时序/BIOS 启动材料）、选料与完整原理图，最坏负载时的瞬态仿真和热设计，装配样机用示波器捕获的正常及异常波形、六盘分时/并发插入测试、功率限制和电池安全报告。没有这些，不应命名为生产版。

## 复现

将两个 Intel 工作簿用 `pdfdetach -saveall 842704-002.pdf` 提取；工作簿不需要随 repo 分发。让 `intel_ballmap.py` 与本脚本同目录（或在 PYTHONPATH），并安装本项目既有的 openpyxl 依赖。

```sh
python3 -m unittest -v test_host_power_contract
python3 host_power_contract.py audit 842704-001_Ballout.xlsx \
  842704-001_Electrical_Specification.xlsx PD6-265H-power-ball-audit.csv
python3 host_power_contract.py trace capture.csv
```

数字事件捕获 CSV 列：`time_ms,pcie_rails_valid,core_well_rails_valid,plt_pwrok,pltrst_n,rsmrst_n`。先采集断电且复位有效的状态，再用严格递增时间记录所有输入变化；每个输入以该时间的完整瞬时快照登记。电源 valid 各自需由对应电源轨实测、并经阈值/去毛刺方案判定。此格式不是模拟示波器的代用品，采样器速度或事件导出若遗漏跳变，脚本无从发现毛刺。八个可复现合成测试包括正常上电/棕断、提前拉高、PCIe 中途掉电重置计时、核心失稳后假电源有效、复位卡住、RSMRST# 下误脉冲、缺少真实启动事件和无效输入。
