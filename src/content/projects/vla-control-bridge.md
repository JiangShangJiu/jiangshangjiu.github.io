---
title: "VLA 到低层控制的桥接执行层"
subtitle: "隔离『5 Hz 动作块 → 500 Hz 伺服环』执行层，在有护栏侧完全不访问真值参考轨迹的条件下，评测包络投影、连续滤波与看门狗降级。"
description: "VLA 桥接执行层故障注入评测：5 Hz 策略替身注入块跳变、包络外幻觉、800 ms 丢块与速度突刺。有护栏侧仅依赖入站动作块、安全包络与运动学边界，不读取任何真值参考。"
heroImage: "/assets/img/projects/vla-control-bridge/poster.webp"
featureVideo:
  src: "/assets/videos/vla-control-bridge/bridge-comparison.mp4"
  poster: "/assets/img/projects/vla-control-bridge/poster.webp"
  aspectRatio: "16 / 9"
  caption: "5 Hz 策略替身故障注入 → 500 Hz MuJoCo 力矩伺服 · 有护栏侧不使用任何真值参考轨迹"
order: 8
evidence: "simulation"
role: "桥接架构与故障用例设计 / 评测验证（AI 辅助仿真脚本实现）"
period: "2026.10 起"
status: "公开故障注入实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "无护栏越界 183.7 mm · 峰值 3.02 m/s"
  - "有护栏越界 0.0 mm · 峰值 0.67 m/s"
  - "无真值先验 · 最大进度滞后 0.98 s"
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

## 要解决的问题

VLA / Diffusion / ACT 类策略以低频（常见 5–20 Hz）输出动作块（Action Chunk），而底层关节伺服环以高得多的频率（500–1000 Hz）运行。中间这一层同时承担动作块校验、块切换边界的连续衔接、推理卡顿时的超时看门狗，以及工作空间安全包络硬约束。

本模块用**确定性策略替身**隔离出这一桥接层做故障注入测试，关键原则是**有护栏执行层严格盲测（Oracle-Free）**：控制器只能读取上游已收到的动作块、本地工作空间包围盒、关节与笛卡尔运动学边界，**绝不能访问真实标称轨迹 `nominal_curve`**（该曲线仅用于上游策略替身生成与事后偏差评估）。本模块**不评价任何 VLA 模型的任务成功率**。

## 桥接管线与四类注入故障

实验以 **5 Hz**（每块 `200 ms`、含 `10` 个航点）的策略替身驱动 **500 Hz** MuJoCo 六轴力矩伺服机械臂跟踪桌面「8」字标称轨迹，并在 $y = +0.16\text{ m}$ 处设置工作空间安全包络墙（有护栏指令额外预留 `2 mm` 伺服跟踪裕度，保证真实连杆末端不擦越边界）：

```mermaid
flowchart LR
  P["5 Hz 确定性策略替身<br/>标称 8 字轨迹 + 4 段定时故障注入"] --> G1["1. 无真值准入校验<br/>内部步速突刺 / 块间跳变 → 拒绝并保持上一合法位置<br/>越出包围盒 → 投影至安全包络内壁"]
  G1 --> G2["2. 超时看门狗 (> 230 ms)<br/>断流时按最大加速度 4.2 m/s² 平滑减速至零"]
  G2 --> G3["3. 二阶受限状态滤波<br/>速度 ≤ 0.68 m/s、加速度 ≤ 4.2 m/s²，保证跨块 C1 连续"]
  G3 --> S["500 Hz 阻尼逆解 + 重力补偿 PD 伺服<br/>MuJoCo 闭环执行与流式进度滞后统计"]
```

在 **10.0 s**（5000 个伺服步）内注入的四类异常参数均由脚本常量直接导出（页面与日志同一来源）：

1. **`1.60 – 2.00 s` 块边界跳变（`BOUNDARY_JUMP`）**：整块叠加 `[+35, +85, -45] mm` 偏移（欧氏跳变幅度 **+102 mm**）；
2. **`3.40 – 4.40 s` 包络外幻觉（`ENVELOPE_EXCURSION`）**：指向 $y = +0.325\text{ m}$（超出 $y = +0.16\text{ m}$ 安全墙 **+165 mm**）；
3. **`5.80 – 6.60 s` 推理卡顿丢块（`CHUNK_DROPOUT`）**：持续 **800 ms** 断流（连续丢失 **4** 个动作块），随后直接下发远端航点；
4. **`8.00 – 8.40 s` 压缩高速突刺（`VELOCITY_SPIKE`）**：块内按 `0.6× → 1.0×` 叠加最高 `[+135, +95, +95] mm` 突刺（峰值偏移 **+190 mm**）。

## 故障注入对照指标

这里的**进度债（`progress_debt_s`）**采用单一、不依赖真值参考的流式时间滞后定义：记录已送达且经安全裁剪的策略航点流，在当前时刻 $t$ 以前单调匹配与当前指令 `cmd_pos` 最接近的策略时间戳 $t_{\mathrm{matched}}$，计算 $\Delta t_{\mathrm{debt}} = \max(0,\,t - t_{\mathrm{matched}})$。两组 5000 步实测统计如下：

| 评测指标（5000 步完整统计） | 无护栏直通（分块线性插值） | 有护栏桥接（无真值先验 · 包络校验与受限滤波） |
| --- | --- | --- |
| 工作空间安全包络最大越界量 | **183.7 mm**（共 **523 步**越出安全墙） | **0.0 mm**（**0 步**违例，全程位于安全墙内） |
| 相对标称路径最大 / 平均侧向偏差 | **236.9 mm** / 28.50 mm | **90.7 mm** / **10.87 mm** |
| 末端实测峰值线速度 | **3.02 m/s** | **0.67 m/s**（受限于指令上限 `0.68 m/s`） |
| 指令加速度峰值范数 $\|\ddot p_{\mathrm{cmd}}\|_{\max}$ | **$1.05\times 10^4\text{ m/s}^2$**（块跳变折角脉冲） | **$4.20\text{ m/s}^2$**（严格贴合上限，$C^1$ 连续） |
| 异常块处理 / 丢块观测数 | 0 / 4 | **9 个异常块拦截或裁剪** / 4 次丢块看门狗制动 |
| 最大流式进度滞后 $\Delta t_{\mathrm{debt},\max}$ | 0.82 s（恢复瞬间暴力跳变追平） | **0.98 s**（断流期平稳停驻并受限追赶） |

因为有护栏侧在 `3.40–4.40 s` 幻觉窗口内**不会偷看标称轨迹**，而是老实把越界指令裁剪并贴在 $y = +0.16\text{ m}$ 安全墙内侧滑行，所以这一段相对中心「8」字路径仍会产生约 **90.7 mm** 的真实侧向偏差——它准确反映了「安全墙保底、不替策略做主」的物理代价。

完整故障定义、保护边界与版本指纹见 [metrics.json](/assets/data/vla-control-bridge/metrics.json)，100 Hz 对齐轨迹与状态日志见 [trajectory.csv](/assets/data/vla-control-bridge/trajectory.csv)。

## 评测范围与边界

- **不替代策略层与运行时监控**：桥接层只守住运动学/工作空间硬包络与指令连续性；对于「在安全包络内把物体抓歪」这类语义级失败无能为力（那属于 [Progress Probes P²](/research/deepdive/progress-probes-vla-runtime-monitoring/) 等策略运行时监控器的职责）。
- **重规划触发边界**：当停滞或进度滞后持续累积时，真机系统应向策略上游发送重采样请求，而不是无限期等待或强行加速追平。
- **公开复现与私有工程区分**：本页全部数据与视频由公开脚本 [generate_vla_bridge_showcase.py](https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_vla_bridge_showcase.py) 生成；早先私有仓库 `upper-body-sim-demos`（入口 `armlab-vla-bridge`）为另一套独立测试工程，其内部基准指标不与本页混用。

## 复现

在本站工程根目录直接运行即可生成完整对比视频、封面与公开日志：

```bash
pip install -r scripts/requirements.txt
python3 scripts/generate_vla_bridge_showcase.py
npm run build
```

加 `--simulate-only --output-root /tmp/bridge-check` 可仅复算 5000 步评测指标。
