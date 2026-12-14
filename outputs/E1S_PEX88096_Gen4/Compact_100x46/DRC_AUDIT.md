# Compact_100x46 原始 PCB / DRC 回读

运行 `/usr/bin/python3 audit_board_drc.py > DRC_AUDIT.json`，再运行 `/usr/bin/python3 test_audit_board_drc.py`。需要 KiCad 10 自带的 `pcbnew` Python 模块。脚本只读，不修改 PCB，不重新铺铜。它锁定原始板、工程设置、DRC、布线报告和上行 CSV 五个 Git blob，输入变化时直接拒绝把旧证据归到新版本。

- 旧 DRC 文件记录的是阶段名称 `Clock_Drill_Reset_Filtered.kicad_pcb`。在发布板上回读匹配全部 499 条接地未连接记录的端点 UUID/网名和涉及的 BGA 焊盘坐标，确认是 U9002 的 499 个不同 `/GND` 球位（板上共 799 个）；342 条为焊盘对焊盘，157 条为焊盘对其他铜箔对象，共涉及 106 个非焊盘 UUID。499 是本报告同时得到的边数和不同球位数，不等于已统计 499 个独立电气岛；未被列出也不代表其他球都按整板供电要求验证通过。
- 四条上行 lane 的 16 根导线、32 个分段都逐端比对了 CSV、连续性记录及发布板上的焊盘网名。连续性标记来自历史回读，不能拿这里的网名比对代替重新验证几何铜箔连通。
- 实测告警对象是一对同位微孔/埋孔，各发生在 `CPU_TX1_P_TX` 和 `CPU_TX2_P_TX`。JSON 索引列出了坐标、精确孔层跨度、物件 UUID，及第一段上行的 CPU 至电容端点。发布板阻抗未验收，禁止据此认定 Gen4/Gen6 合规。
