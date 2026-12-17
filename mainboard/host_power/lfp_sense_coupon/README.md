# 电池电流采样 RC 验证板

一块独立的 23 × 11 mm 两层 Kelvin 差分滤波验证板，仅用于建立电流读数前端；不接载流主回路，不取代电池保护板。两路顶层均布通；J1.1/2 是分流器专用 Kelvin 正/负采样，J2.1/2 连接测量端 SRP/SRN。各腿串 100 Ω，SRP 与 SRN 间 100 nF，R/C 采用 0805。这三个值来自 [TI BQ76942 数据手册 16.3](https://www.ti.com/lit/ds/symlink/bq76942.pdf)，正式版将 RC 紧挨监测芯片，不把试验插针和线束直接带入 PCB。

`python3 simulate_rc.py` 使用 libngspice 跑 17 个工况：理想差分阶跃，100 W 模拟低压点按 10 V / 90% 效率 / 1 mΩ 得 11.111 mV，反向用 −3 mV；R 分别 ±1%、C ±10%。标称达到最终幅度 99% 需 92.1 μs，容差 82.1–102.3 μs。结果是 **RC 建立时间，不是过流或短路关断时间**，无 BQ76942 模型、寄生及大电流温升。采样增益、零漂、过滤对比较器响应、阈值、并联电芯偏流、分流器选型及保护板走线尚待真实硬件。

`kicad-cli pcb drc --exit-code-violations -o drc.json --format json lfp-sense.kicad_pcb` 在具备可写 KiCad 项目/配置目录的环境执行，板与主保护器均未放行生产。

KiCad 10.0.8 在项目库表下完成复检：调整的是参考标识层，铜线未改，DRC 0 违规、0 未连接。
