---
title: "VLA 到低层控制的桥接执行层"
titleEn: "Oracle-Free VLA-to-Servo Execution Bridge"
subtitle: "隔离『5 Hz 动作块 → 500 Hz 伺服环』执行层，在有护栏侧完全不访问真值参考轨迹的条件下，评测包络投影、连续滤波与看门狗降级。"
description: "VLA 桥接执行层故障注入评测：5 Hz 策略替身注入块跳变、包络外幻觉、800 ms 丢块与速度突刺。有护栏侧仅依赖入站动作块、安全包络与运动学边界，不读取任何真值参考。"
summaryEn: "Oracle-free safety bridge between 5 Hz action chunks and a 500 Hz MuJoCo servo loop under 4 deterministic fault injections: 0.0 mm workspace violation (down from 183.7 mm), peak speed 3.02 → 0.67 m/s, and C1-continuous acceleration."
heroImage: "/assets/img/projects/vla-control-bridge/poster.webp"
featureVideo:
  src: "/assets/videos/vla-control-bridge/bridge-comparison.mp4"
  poster: "/assets/img/projects/vla-control-bridge/poster.webp"
  aspectRatio: "16 / 9"
  caption: "5 Hz 策略替身故障注入 → 500 Hz MuJoCo 力矩伺服 · 有护栏侧不使用任何真值参考轨迹"
order: 10
category: "embodied-execution"
outcomes:
  - "simulation"
  - "open-source"
  - "engineering-application"
evidence: "simulation"
featured: false
role: "桥接架构与故障用例设计 / 评测验证（AI 辅助仿真脚本实现）"
period: "2026.10 起"
status: "公开故障注入实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "安全墙越界 183.7 → 0.0 mm"
  - "峰值速度 3.02 → 0.67 m/s"
  - "无真值先验 · 进度滞后 0.98 s"
metricsEn:
  - "Envelope Violation: 183.7 → 0.0 mm"
  - "Peak Speed: 3.02 → 0.67 m/s"
  - "Oracle-Free · 0.98 s Max Lag"
keywordsEn:
  - "Action Chunk Guard"
  - "Watchdog Braking"
  - "C1 Trajectory Filter"
  - "Fault Injection"
stack:
  - "Python"
  - "MuJoCo"
  - "动作块校验"
  - "在线状态滤波"
highlights:
  - value: "183.7 → 0.0 mm"
    label: "工作空间安全墙最大越界量（违例 523 步 → 0 步）"
  - value: "236.9 → 90.7 mm"
    label: "故障期相对标称路径最大侧向偏差（均值 28.5 → 10.9 mm）"
  - value: "3.02 → 0.67 m/s"
    label: "末端峰值速度（指令加速度峰值 1.05×10⁴ → 4.20 m/s²）"
  - value: "0.98 s"
    label: "看门狗减速与异常块拦截引入的最大流式进度滞后（无真值依赖）"
buttons:
  - label: "桥接评测指标"
    url: "/assets/data/vla-control-bridge/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "逐样本轨迹 CSV"
    url: "/assets/data/vla-control-bridge/trajectory.csv"
    icon: "lucide:file-spreadsheet"
  - label: "复现脚本源码"
    url: "https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_vla_bridge_showcase.py"
    icon: "simple-icons:github"
    external: true
  - label: "笔记：Pi 系列 VLA 原理"
    url: "/posts/Pi系列VLA原理解析/"
    icon: "lucide:book-open"
  - label: "笔记：Ruckig 在线轨迹"
    url: "/posts/Ruckig-原理解析/"
    icon: "lucide:book-open"
tags:
  - "仿真"
  - "VLA"
  - "执行层"
  - "轨迹插值"
---

## 1. 概述（Overview）

本项目将「5 Hz 低频 VLA/模仿学习动作块（Action Chunk）→ 500 Hz 高频机器人伺服控制环」之间的**桥接执行层**从具体大模型权重中隔离出来，采用**严格盲测（Oracle-Free）原则**与**四类确定性故障注入**，在 MuJoCo 500 Hz 力矩闭环上定量评测动作块准入校验、安全包络投影、超时看门狗制动与二阶受限状态滤波的工程效果与物理代价。

---

## 2. 研究动机（Motivation）

端到端 VLA 策略通常以 5–20 Hz 输出未来若干步的离散动作块，而机械臂底层力矩/位置伺服运行在 500–1000 Hz。当策略推理出现网络/GPU 卡顿丢块、块边界不连续跳变、幻觉超出工作台安全围栏或单步速度突刺时，若将动作块简单线性插值直通底层伺服，极易引发过流停机、剧烈机械冲击乃至碰撞危险。同时，许多测试护栏若隐含了真值参考轨迹信息，则会高估真实盲测场景的恢复能力。

---

## 3. 主要贡献与范围（Contributions）

- **严格盲测桥接架构（Engineering Application）**：设计完全不访问上游标称参考曲线 `nominal_curve` 的在线执行桥接层，仅依据入站动作块、本地工作空间包围盒及运动学速率上限决策。
- **故障注入基准与滞后度量（Benchmark & Validation）**：构造覆盖块跳变、包络外幻觉、800 ms 断流与高速突刺的四阶段故障注入基准，并提出不依赖真值的流式进度滞后（`progress_debt_s`）定量指标，对比直通插值与有护栏桥接的行为边界。

---

## 4. 方法与原理（Methodology）

以 **5 Hz**（每块 `200 ms`、含 `10` 个航点）确定性策略替身驱动 **500 Hz** MuJoCo 六轴力矩伺服臂跟踪桌面「8」字标称轨迹，并在 $y = +0.16\text{ m}$ 处设置工作空间安全墙（有护栏指令额外预留 `2 mm` 伺服跟踪裕度）。核心三道防护机制：

1. **无真值准入校验与包络投影**：检查块间跳变（$> 45\text{ mm}$）及内部步速突刺，异常块予以拦截并保持上一合法目标；超出包围盒 $[0.30, -0.16, 0.17]\text{–}[0.56, +0.16, 0.42]\text{ m}$ 的航点投影回安全内壁；
2. **超时看门狗制动**：若超过 `230 ms` 未收到新动作块，触发看门狗按最大减速度 `4.2 m/s²` 平滑减速至静止；
3. **二阶受限状态滤波**：将离散航点经速度受限（$\le 0.68\text{ m/s}$）、加速度受限（$\le 4.2\text{ m/s}^2$）二阶滤波器整形，保证跨块切换与恢复阶段的 $C^1$ 连续性。

**流式进度滞后定义（无真值依赖）**：记录已送达且经安全裁剪的策略航点流，在当前时刻 $t$ 以前单调匹配与当前指令 `cmd_pos` 最接近的策略时间戳 $t_{\mathrm{matched}}$，计算 $\Delta t_{\mathrm{debt}} = \max(0,\,t - t_{\mathrm{matched}})$。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  P["5 Hz 确定性策略替身<br/>标称 8 字轨迹 + 4 段定时故障注入"] --> G1["1. 无真值准入校验<br/>块间跳变 / 突刺 → 拒绝并保持上一合法位置<br/>越出包围盒 → 投影至安全包络内壁"]
  G1 --> G2["2. 超时看门狗 (> 230 ms)<br/>断流时按最大加速度 4.2 m/s² 平滑减速至零"]
  G2 --> G3["3. 二阶受限状态滤波<br/>速度 ≤ 0.68 m/s、加速度 ≤ 4.2 m/s²，保证跨块 C1 连续"]
  G3 --> S["500 Hz 阻尼逆解 + 重力补偿 PD 伺服<br/>MuJoCo 闭环执行与流式进度滞后统计"]
```

10.0 s（5000 个伺服步）内注入的四类故障参数：
1. **`1.60 – 2.00 s` 块边界跳变（`BOUNDARY_JUMP`）**：整块叠加 `[+35, +85, -45] mm` 偏移（**+102 mm**）；
2. **`3.40 – 4.40 s` 包络外幻觉（`ENVELOPE_EXCURSION`）**：指向 $y = +0.325\text{ m}$（超出安全墙 **+165 mm**）；
3. **`5.80 – 6.60 s` 推理卡顿丢块（`CHUNK_DROPOUT`）**：持续 **800 ms** 断流（连续丢失 **4** 个动作块），随后直接下发远端航点；
4. **`8.00 – 8.40 s` 压缩高速突刺（`VELOCITY_SPIKE`）**：块内叠加最高 `[+135, +95, +95] mm` 突刺（峰值偏移 **+190 mm**）。

---

## 6. 演示与可视化（Demonstration）

页面顶部对比视频同步回放「无护栏分块线性插值直通」与「有护栏无真值桥接执行」在四段故障窗口下的末端运动、工作空间安全墙碰撞边界及速度/加速度脉冲响应。

---

## 7. 实验结果（Experimental Results）

5000 个 500 Hz 伺服步（CSV 按 100 Hz 采样导出）完整对照如下：

| 评测指标（5000 步完整统计） | 无护栏直通（分块线性插值） | 有护栏桥接（无真值先验 · 包络校验与受限滤波） |
| --- | --- | --- |
| 工作空间安全包络最大越界量 | **183.7 mm**（共 **523 步**越出安全墙） | **0.0 mm**（**0 步**违例，全程位于安全墙内） |
| 相对标称路径最大 / 平均侧向偏差 | **236.9 mm** / 28.50 mm | **90.7 mm** / **10.87 mm** |
| 末端实测峰值线速度 | **3.02 m/s** | **0.67 m/s**（受限于指令上限 `0.68 m/s`） |
| 指令加速度峰值范数 $\|\ddot p_{\mathrm{cmd}}\|_{\max}$ | **$1.05\times 10^4\text{ m/s}^2$**（块跳变折角脉冲） | **$4.20\text{ m/s}^2$**（严格贴合上限，$C^1$ 连续） |
| 异常块处理 / 丢块观测数 | 0 / 4 | **9 个异常块拦截或裁剪** / 4 次丢块看门狗制动 |
| 最大流式进度滞后 $\Delta t_{\mathrm{debt},\max}$ | 0.82 s（恢复瞬间暴力跳变追平） | **0.98 s**（断流期平稳停驻并受限追赶） |

完整统计见 [metrics.json](/assets/data/vla-control-bridge/metrics.json)，100 Hz 状态轨迹日志见 [trajectory.csv](/assets/data/vla-control-bridge/trajectory.csv)。

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **盲测代价的真实呈现**：在 `3.40–4.40 s` 幻觉窗口内，有护栏侧由于绝不偷看标称中心路径，只能老实将越界指令投影在 $y = +0.16\text{ m}$ 安全墙内侧滑行，从而客观产生 `90.7 mm` 侧向偏差——这体现了「工程执行层只守安全底线、不替策略做语义主宰」的原则。
- **断流恢复的滞后 vs 冲击权衡**：丢块 `800 ms` 后策略重新下发远端目标，直通侧虽“滞后略小”（0.82 s）却以高达 $1.05\times 10^4\text{ m/s}^2$ 指令冲击和 3.02 m/s 飞车为代价；受限滤波将最大滞后控制在 `0.98 s` 的同时保证加速度严格 $\le 4.20\text{ m/s}^2$。

---

## 9. 局限性与边界（Limitations）

- **实验条件安全验证 vs 严格理论安全证明**：本页的 `0.0 mm` 越界是在该组特定故障注入、固定 2 mm 伺服跟踪裕度与给定动力学参数下**实验验证**得到的工程结果，**不等同于基于控制障碍函数（CBF）或后向可达集（Backward Reachability）对任意扰动成立的严格理论安全性保证**。
- **末端 TCP 包络 vs 全连杆/力控约束**：当前护栏校验针对末端 TCP 三维工作空间包围盒与笛卡尔速度/加速度界限，尚未覆盖全连杆扫掠自碰撞避障或接触力矩限幅。
- **不替代语义监控与上层重规划**：对于「在安全包络内把物体抓歪」这类语义级失败，执行护栏无能为力（需配合 [Progress Probes P²](/research/deepdive/progress-probes-vla-runtime-monitoring/) 等运行时监测向策略请求重采样）。
- **私有工程区分**：早先私有测试入口 `armlab-vla-bridge` 与本公开复现脚本相互独立，指标不混用。

---

## 10. 复现说明（Reproduction）

```bash
pip install -r scripts/requirements.txt
python3 scripts/generate_vla_bridge_showcase.py
npm run build
```

加 `--simulate-only --output-root /tmp/bridge-check` 可仅复算 5000 步评测指标。源码见 [generate_vla_bridge_showcase.py](https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_vla_bridge_showcase.py)。

---

## 11. 参考文献与延伸阅读（References）

- L. Berscheid, T. Kröger. *Jerk-limited Real-Time Trajectory Generation with Arbitrary Target States (Ruckig)*. RSS 2021.
- A. D. Ames et al. *Control Barrier Functions: Theory and Applications*. ECC 2019（对照：理论安全证明与工程包络滤波之差异）.
- 站内配套阅读：[Pi 系列 VLA 原理解析](/posts/Pi系列VLA原理解析/) · [Ruckig 原理解析](/posts/Ruckig-原理解析/) · [VLA 机器人操作](/projects/vla-robot-operation/) · [Progress Probes P² 精读](/research/deepdive/progress-probes-vla-runtime-monitoring/)
