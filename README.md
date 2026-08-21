# 矿用连接巷道低成本混合补盲覆盖系统（Mine-Tunnel RIS Cover）

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

> **解决矿山井下连接巷道（联络巷/斜巷/横贯）无线信号盲区的低成本混合补盲方案**
> 馈线耦合拾取 + 低损介质传输 + 无源 RIS/定向天线末端辐射，目标 4G/5G 覆盖，架构预留 6G（RIS 为 IMT-2030 关键技术）

---

## 背景与问题

煤矿智能化建设要求井下无线网络全覆盖，但连接巷道（典型长度 50–100 米）无独立设备，长期处于信号盲区。现有方案均不理想：

| 方案 | 成本/巷道 | 回传 | 供电 | 覆盖 50–100m | 问题 |
|-----|---------|------|------|------------|------|
| 漏缆延伸 | 1–2.3 万元 | 无 | 无 | 满足 | 成本高、施工周期长 |
| 矿用微基站 | 数万元/点 | 需光纤/网线 | 需防爆电源 | 满足 | 成本与回传负担重 |
| 市售无源 RIS | 数千元 | 无 | 无 | **不满足** | 实测仅约 10m（双跳损耗） |
| **本方案（混合补盲）** | **0.3–0.6 万元** | **无** | **无源段零功耗** | **满足** | — |

市售无源 RIS 实测覆盖约 10 米：无源反射为“基站→反射面→终端”双跳链路，两段路径损耗叠加，覆盖距离受物理限制。本项目的核心洞察是——**不要在末端做“第二次双跳反射”，而是把主巷道馈线里的强信号用低损介质直接搬运到盲区再辐射**。

## 系统架构

```
主巷道（已有基站 + 馈线/漏缆）
   │
   ├─ ① 信号拾取：定向耦合器（-10~-30dB 分级可调，插入损耗<0.1dB）
   │        从基站馈线近端分路，不影响既有覆盖
   │
   ├─ ② 传输：低损同轴（1/2" 超柔，1.8GHz 约 0.06dB/m）
   │        50–100m 首选；>100m 或多末端改用光纤+远端射频
   │
   └─ ③ 末端辐射：无源 RIS（相位可配置，聚焦波束 +10~15dB）
                   或低成本定向天线（8–12dBi）
                         │
                         └─ 覆盖连接巷道 50–100m 纵深
```

三种配置形态：

| 形态 | 传输段 | 末端 | 供电 | 适用场景 |
|-----|-------|------|------|---------|
| A（推荐） | 低损同轴 | 无源 RIS/定向天线 | 全程无源零功耗 | 50–100m 单巷道 |
| B | 低损同轴 | 无源 RIS | 全程无源 | 需定向波束覆盖 |
| C | 光纤+远端射频 | 天线/RIS | 末端 ≤5W（隔爆箱） | >100m 或多末端 |

## 仿真结果（链路预算）

`1_Link_Budget/link_budget.py` 对 1.8/2.6 GHz × 天线/RIS 共 6 种配置做链路预算仿真（对数距离巷道传播模型，巷道路径损耗指数 n<2 体现波导效应，含 15dB 工程余量），结果如下：

![RSRP vs 巷道纵深](1_Link_Budget/results/rsrp_curves.png)

| 配置 | RSRP@50m | RSRP@100m | 裕量@100m（对-105dBm） |
|-----|---------|----------|----------------------|
| 1.8GHz + 无源RIS（1-bit, 14dB） | **-49.0 dBm** | **-53.9 dBm** | **+51.1 dB** |
| 1.8GHz + 定向天线（10dBi） | -53.0 dBm | -57.9 dBm | +47.1 dB |
| 1.8GHz + RIS（理想, 18dB） | -45.0 dBm | -49.9 dBm | +55.1 dB |
| 2.6GHz + RIS（1-bit） | -57.9 dBm | -63.6 dBm | +41.4 dB |
| 2.6GHz + 定向天线 | -61.9 dBm | -67.6 dBm | +37.4 dB |

**结论：** 近端耦合方案功率裕量充足——6 种配置全部可完整覆盖 100 米连接巷道（边缘裕量 37–55dB），矿用 4G（1.8GHz）较 5G（2.6GHz）优约 9dB，印证"频段越低越适合巷道覆盖"的物理规律；无源 RIS 末端较定向天线再优约 4dB。详见 [链路预算报告](docs/link_budget_report.md)。

## 环境适应性（高温/高湿/粉尘/防爆）

- 温度：-20～+60℃（深部采区高温段），无源器件无发热点
- 高湿：IP68 全密封接头 + 穿管布放 + 防凝露设计
- 粉尘：煤尘导电吸波，末端倾斜安装防积尘 + IP65 可清洁外壳
- 防爆：无源段不含储能器件，本质安全风险低；有源段（形态 C）隔爆箱 + 本安电源，按 MA 认证设计

## 快速开始

```bash
# 1. 依赖
pip install numpy matplotlib pytest

# 2. 运行链路预算仿真
python 1_Link_Budget/link_budget.py                 # 默认 1.8/2.6GHz，100m 巷道
python 1_Link_Budget/link_budget.py --freq 1.8 --tunnel-len 80 --coupling-db -25

# 3. RIS 阵列 1-bit 量化波束仿真（方向图/量化损失/镜像波束）
python 2_RIS_Array/ris_array_sim.py --theta 30 --out 2_RIS_Array/results

# 4. 井下实测数据校准（拟合巷道路径损耗指数 n）
python 3_Field_Test/calibrate_tunnel_model.py --input 3_Field_Test/field_test_template.csv --out 3_Field_Test/results

# 5. 运行测试
pytest -v
```

链路预算输出：`rsrp_curves.png`（曲线图）、`coverage_summary.csv`（覆盖汇总）、`link_budget.json`（参数与结果）。RIS 阵列输出：`ris_pattern.png`（方向图）、`ris_summary.json`（量化损失/主瓣宽度/镜像波束）。校准输出：`calibration_curve.png`、`calibration_report.json`。

## 目录结构

```
mine-tunnel-ris-cover/
├── README.md                      # 本文档
├── LICENSE                        # MIT
├── 1_Link_Budget/
│   ├── link_budget.py             # 链路预算仿真（两段式巷道传播模型）
│   └── results/                   # 仿真结果（图/CSV/JSON）
├── 2_RIS_Array/
│   ├── ris_array_sim.py           # RIS 阵列 1-bit 量化波束仿真
│   └── results/                   # 方向图/量化损失/镜像波束结果
├── 3_Field_Test/
│   ├── field_test_template.csv    # 井下实测数据采集模板
│   ├── calibrate_tunnel_model.py  # 传播模型校准（拟合 n）
│   └── results/                   # 校准曲线与报告
├── tests/
│   ├── test_link_budget.py        # pytest 单元测试（11 项）
│   ├── test_ris_array.py          # RIS 阵列测试（6 项）
│   └── test_calibrate.py          # 校准脚本测试（4 项）
├── docs/
│   ├── link_budget_report.md      # 链路预算方法与结论
│   ├── system_design.md           # 系统设计（模块/环境/防爆/技术继承）
│   ├── ris_array_design.md        # RIS 阵列详细设计与 1-bit 量化优化
│   ├── coupler_spec.md            # 耦合器分级可调工程样机规格书
│   ├── field_test_plan.md         # 井下实测与模型校准方案
│   └── env_test_ma_cert.md        # 环境试验与 MA 认证预研
└── .github/workflows/ci.yml       # CI（多 Python 版本测试 + 仿真复现）
```

## 与 PLFM-RIS 的技术继承

本项目的末端无源 RIS 方案继承自 [PLFM-RIS-Enhanced](https://github.com/realsunmiao/PLFM-RIS-Enhanced)（低成本可重构超表面雷达）：RIS 阵列设计方法（PIN+变容、相位控制）、控制逻辑（FPGA→MCU 准静态配置）、以及“仿真-数据集-测试-文档”的工程化方法。频段由 10.5GHz（雷达）调整为 1.8/2.6GHz（矿用 4G/5G 通信），功能由“雷达收发”改造为“无源反射”。

## 设计交付与规划

已完成设计交付（工程方案级，含可复现仿真）：

- [x] **末端无源 RIS 阵列详细设计与 1-bit 量化优化** — 8×8 阵列、量化损失 3dB、主瓣 15°，详见 [ris_array_design.md](docs/ris_array_design.md)（仿真：`2_RIS_Array/ris_array_sim.py`）
- [x] **耦合器分级可调工程样机** — 5 档耦合度、插损<0.1dB、BOM 约 1000 元，详见 [coupler_spec.md](docs/coupler_spec.md)
- [x] **井下实测数据与模型校准** — 实测方案、采集模板与 n 拟合工具，详见 [field_test_plan.md](docs/field_test_plan.md)（工具：`3_Field_Test/`）
- [x] **环境试验与 MA 认证预研** — 试验项目表、MA 申办路径（6–12 个月）、防爆设计要点，详见 [env_test_ma_cert.md](docs/env_test_ma_cert.md)

规划中（设计→工程落地）：

- [ ] 单元级电磁全波仿真（HFSS/CST）与 RIS 样片加工、暗室方向图实测
- [ ] 耦合器样机加工与实验室 S 参数测试
- [ ] 井下试点（陕西煤企体系）与模型校准回填
- [ ] 环境摸底试验与 MA 认证送检
- [ ] 6G 频段扩展预研（RIS 为 IMT-2030 6G 关键技术）
