---
title: "VLA 到低层控制的桥接执行层"
subtitle: "用确定性策略替身隔离出『5 Hz 动作块 → 500 Hz 伺服环』这一层，把包络裁剪、连续重参数化与缺块降级做成可独立故障注入评测的模块。"
description: "VLA 桥接执行层故障注入评测：5 Hz 策略替身注入块边界跳变、越界幻觉、800 ms 推理丢块与速度突刺，在 500 Hz MuJoCo 力矩伺服下对照无护栏直通与有护栏桥接。"
heroImage: "/assets/img/projects/vla-control-bridge/poster.webp"
featureVideo:
  src: "/assets/videos/vla-control-bridge/bridge-comparison.mp4"
  poster: "/assets/img/projects/vla-control-bridge/poster.webp"
  aspectRatio: "16 / 9"
  caption: "5 Hz 策略替身故障注入 → 500 Hz MuJoCo 力矩伺服 · 四段确定性动作块故障对照"
order: 8
role: "独立完成（桥接层架构 / 故障注入替身 / 包络与连续性评测脚本）"
period: "2026.10 起"
status: "故障注入对照实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "无护栏越界 183.7 mm · 峰值 3.02 m/s"
  - "有护栏越界 0.0 mm · 侧偏峰值 3.4 mm"
  - "安全降级最大进度债 2.69 s"
stack:
  - "Python"
  - "MuJoCo"
  - "动作块校验"
  - "在线重参数化"
highlights:
  - value: "183.7 → 0 mm"
    label: "工作空间安全墙最大越界量（违例 523 步 → 0 步）"
  - value: "236.9 → 3.4 mm"
    label: "故障注入下相对标称路径的最大侧向偏差"
  - value: "3.02 → 0.28 m/s"
    label: "末端实测峰值速度（有护栏加速度严格受限于 4.2 m/s²）"
  - value: "2.69 s"
    label: "拦截 11 个异常块 + 4 次丢块引入的最大进度债"
buttons:
  - label: "桥接评测指标"
    url: "/assets/data/vla-control-bridge/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "逐样本轨迹 CSV"
    url: "/assets/data/vla-control-bridge/trajectory.csv"
    icon: "lucide:file-spreadsheet"
  - label: "笔记：Pi 系列 VLA 原理"
    url: "/posts/Pi系列VLA原理解析/"
    icon: "lucide:book-open"
  - label: "笔记：Ruckig 在线轨迹"
    url: "/posts/Ruckig-原理解析/"
    icon: "lucide:book-open"
  - label: "原始多模块仓库（需权限）"
    url: "https://cursor.com/codebase/zhang-gemeng/upper-body-sim-demos"
    icon: "lucide:code"
    external: true
tags:
  - "仿真"
  - "VLA"
  - "执行层"
  - "轨迹插值"
---

## 要解决的问题

VLA / Diffusion / ACT 类策略以低频（常见 5–20 Hz）输出动作块（Action Chunk），而底层关节伺服环以高得多的频率（500–1000 Hz）运行。中间这一层同时承担四件事：动作块合法性检查、块内插值与块切换边界的连续衔接、推理卡顿/丢块时的超时看门狗，以及工作空间安全包络硬约束。

多数工程代码把这层逻辑散落在推理脚本里，与具体 GPU 模型和硬件驱动绑死，**无法单独做边界测试**。我在第一份工作做 [VLA 真机操作](/projects/vla-robot-operation/) 联调时，大量真机抖动与越界冲击都出在这一层而非模型权重。本模块用**确定性策略替身**替代大模型推理，专门在故障注入下评测桥接执行层的安全包络与连续性——**不评价任何 VLA 模型的任务成功率**。

## 桥接管线与四类注入故障

实验以 **5 Hz**（每块 `200 ms`、含 `10` 个航点）的策略替身驱动 **500 Hz** MuJoCo 六轴力矩伺服机械臂跟踪桌面「8」字标称轨迹，并在 $y = +0.16\text{ m}$ 处设置工作空间安全包络墙（画面半透明红板）：

```mermaid
flowchart LR
  P["5 Hz 确定性策略替身<br/>标称 8 字轨迹 + 4 段定时故障注入"] --> G1["1. 动作块准入校验<br/>工作空间包络 / 块内速度突刺 / 块间跳变门限"]
  G1 -->|"合法块通过 / 异常块降级保持"| G2["2. 看门狗与虚拟相位门控<br/>超时 > 230 ms 平滑制动，追赶限速 ≤ 1.48×"]
  G2 --> G3["3. 二阶速度/加速度受限滤波<br/>保证指令位置与速度跨块 C1 连续"]
  G3 --> S["500 Hz 阻尼逆解 + 重力补偿力矩伺服<br/>MuJoCo 闭环执行与进度债统计"]
```

在 **10.0 s**（5000 个伺服步）内按固定时间表依次注入四类典型上游异常：

1. **`1.60 – 2.00 s` 块边界跳变（`BOUNDARY_JUMP`）**：策略切换时首航点突跳约 `95 mm`，测试跨块衔接是否产生加速度脉冲；
2. **`3.40 – 4.40 s` 包络外幻觉（`ENVELOPE_EXCURSION`）**：连续输出指向 $y = +0.325\text{ m}$ 的越界动作块（超出安全墙 `165 mm`）；
3. **`5.80 – 6.60 s` 推理卡顿丢块（`CHUNK_DROPOUT`）**：模拟 `800 ms` 推理阻塞（连续丢失 `4` 个块），随后突然下发远端追赶块；
4. **`8.00 – 8.40 s` 压缩高速突刺（`VELOCITY_SPIKE`）**：航点间距异常放大，隐含超出正常上限的高速前冲。

## 故障注入对照指标

两组共享同一套 500 Hz 底层重力补偿 PD 力矩伺服与完全一致的上游替身输出，5000 步实测统计如下：

| 评测指标（5000 步完整统计） | 无护栏直通（分块线性插值） | 有护栏桥接（包络校验 + 在线重参数化） |
| --- | --- | --- |
| 工作空间安全包络最大越界量 | **183.7 mm**（共 **523 步**越出安全墙） | **0.0 mm**（**0 步**违例，全程位于包络内） |
| 相对标称路径最大 / 平均侧向偏差 | **236.9 mm** / 28.50 mm | **3.44 mm** / **1.35 mm** |
| 末端实测峰值线速度 | **3.02 m/s** | **0.28 m/s**（受限于指令上限 `0.72 m/s`） |
| 指令加速度峰值范数 $\|\ddot p_{\mathrm{cmd}}\|_{\max}$ | **$1.05\times 10^4\text{ m/s}^2$**（块跳变速度折角） | **$4.20\text{ m/s}^2$**（严格贴合设计上限，$C^1$ 连续） |
| 异常块拦截数 / 丢块观测数 | 0 / 4 | **11 个异常块降级** / 4 次丢块平滑减速 |
| 最大进度债 $\Delta t_{\mathrm{debt},\max}$ | 0.80 s（恢复瞬间暴力跳变追平） | **2.69 s**（用受控时间滞后换取空间与速度安全） |

这里把「**进度债（Progress Debt）**」单独列为核心指标，是因为安全护栏不可能凭空变出物理可行性：当上游持续喂入越界块或发生 `800 ms` 断流时，有护栏桥接选择暂停/降速并在恢复正常块流后以不超过 `1.48×` 的虚拟相位速率受限追赶，把原本会砸穿安全墙的 **183.7 mm 空间越界**与 **3.02 m/s 速度突刺**显式转化为最长 **2.69 s** 的时间滞后。

完整故障时间表、包络参数与版本指纹见 [metrics.json](/assets/data/vla-control-bridge/metrics.json)，5000×2 行逐周期记录见 [trajectory.csv](/assets/data/vla-control-bridge/trajectory.csv)。

## 评测范围与边界

- **不替代策略层与运行时监控**：桥接层只守住运动学/工作空间硬包络与指令连续性；对于「在安全包络内把杯子抓歪」这类语义级失败无能为力（那属于 [Progress Probes P²](/research/deepdive/progress-probes-vla-runtime-monitoring/) 等策略运行时监控器的职责）。
- **感知闭环重规划**：当进度债累积过大时，真机系统应触发上游重新采样观测并重推理新动作块，而非盲目追赶旧开环轨迹。
- **执行器动态**：仿真采用带力矩限幅的 MuJoCo 刚体动力学，不含电机电流环饱和退磁与通信总线微秒级抖动。

## 代码与复现

在本站工程根目录直接运行即可生成完整对比视频、WebP 封面与 CSV/JSON 数据：

```bash
python3 scripts/generate_vla_bridge_showcase.py
npm run build
```

加 `--simulate-only --output-root /tmp/bridge-check` 可仅复算 5000 步评测指标。多模块原始工程入口同时保留在私有仓库（`armlab-vla-bridge`）。
