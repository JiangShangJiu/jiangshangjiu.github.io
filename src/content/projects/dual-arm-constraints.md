---
title: "双臂协同与相对约束控制"
titleEn: "Dual-Arm Cooperative & Relative Constraint Control"
subtitle: "一侧手臂限速时，公共运动与双手相对位置发生冲突：对比硬约束 QP 与加权融合 QP 的取舍，并验证 Galaxea R1 动力学闭环中的三级 HQP 跟踪。"
description: "双 Kinova Gen3 的速度级 QP 运动学对照，以及 R1 双臂的 MuJoCo 动力学跟踪实验。提供对照视频、逐样本日志与复现入口，分别测量相对约束残差与实际末端误差。"
summaryEn: "Dual Kinova Gen3 velocity-QP conflict ablation (strict hard equality 0.019 mm vs weighted 6.270 mm peak relative error under 1:10 speed limit) and Galaxea R1 12-DOF 3-level HQP dynamics closed-loop (800/800 solves, 0.493 mm peak error)."
heroImage: "/assets/img/projects/dual-arm-constraints/poster.webp"
previewVideos:
  - src: "/assets/videos/dual-arm-constraints/dual-arm-comparison.mp4"
    poster: "/assets/img/projects/dual-arm-constraints/poster.webp"
    aspectRatio: "16 / 9"
    title: "运动学对照"
    caption: "Kinova 双七轴 QP 对照｜左臂限速冲突下，硬等式保持相对位移（峰值 0.019 mm），加权融合让出相对精度（峰值 6.27 mm）。"
  - src: "/assets/videos/dual-arm-constraints/r1-hqp.mp4"
    poster: "/assets/img/projects/dual-arm-constraints/r1-hqp.webp"
    aspectRatio: "4 / 3"
    title: "动力学跟踪"
    caption: "Galaxea R1 固定底盘双臂｜MuJoCo 物理步进 + 严格优先级 HQP + 关节伺服，800 次求解零失败，相对位置误差峰值 0.493 mm。"
featureVideo:
  src: "/assets/videos/dual-arm-constraints/dual-arm-comparison.mp4"
  poster: "/assets/img/projects/dual-arm-constraints/poster.webp"
  aspectRatio: "16 / 9"
  caption: "双七轴 QP 运动学对照 · 同一目标、相同限速 · 连线表示虚拟双手关系"
order: 7
category: "bimanual-compliant"
outcomes:
  - "simulation"
  - "open-source"
  - "algorithm-reproduction"
evidence: "simulation"
featured: false
role: "任务建模 / QP 与 HQP 对照 / 可复现展示"
period: "2026.10 起"
status: "运动学对照 + 动力学跟踪 · 视频与日志已发布"
math: true
mermaid: true
metrics:
  - "相对峰值误差：硬约束 0.019 / 融合 6.27 mm"
  - "R1 HQP：800 / 800 成功 · 峰值 0.493 mm"
  - "零空间泄漏范数 5.22×10⁻¹⁵"
metricsEn:
  - "Hard QP 0.019 vs Weighted 6.27 mm"
  - "R1 HQP: 800/800 · 0.493 mm Peak"
  - "Nullspace Leakage 5.22×10⁻¹⁵"
keywordsEn:
  - "Velocity QP"
  - "Strict HQP"
  - "Relative Jacobian"
  - "12-DOF R1 Dynamics"
stack:
  - "Python"
  - "MuJoCo"
  - "SciPy"
  - "二次规划 / HQP"
highlights:
  - value: "0.019 / 6.27 mm"
    label: "Kinova 运动学对照的相对误差峰值（硬等式 vs 等权融合）"
  - value: "56.1% / 56.6%"
    label: "两组左臂关节速度饱和占比，确认处于同等限速冲突"
  - value: "0.493 mm"
    label: "R1 动力学闭环的相对位置误差峰值（RMS 0.170 mm）"
  - value: "800 / 800"
    label: "R1 动力学实验中三级优先级 HQP 求解成功次数（零失败）"
buttons:
  - label: "QP 对照数据"
    url: "/assets/data/dual-arm-constraints/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "R1 动力学报告"
    url: "/assets/data/dual-arm-constraints/r1-summary.json"
    icon: "lucide:file-spreadsheet"
  - label: "复现脚本源码"
    url: "https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_dual_arm_showcase.py"
    icon: "simple-icons:github"
    external: true
  - label: "笔记：双臂 QP 协同控制"
    url: "/posts/双臂QP协同控制/"
    icon: "lucide:book-open"
  - label: "笔记：双臂协同操作"
    url: "/posts/双臂协同操作/"
    icon: "lucide:book-open"
tags:
  - "仿真"
  - "双臂协同"
  - "二次规划"
  - "冗余机械臂"
---

## 1. 概述（Overview）

本项目通过两项相互分离、指标独立解释的仿真实验，系统研究双臂协同控制中的**任务冲突优先级取舍**与**关节伺服动力学跟踪精度**：

1. **实验一（双 Kinova Gen3 14-DOF 速度级 QP 运动学对照）**：当一侧手臂因 1:10 不对称关节限速而陷入饱和时，对比「将相对位移作为硬等式约束（`strict`）」与「将相对位移与公共运动等权加权融合（`weighted`）」的定量差异；
2. **实验二（Galaxea R1 固定底盘 12-DOF HQP 动力学闭环）**：在 500 Hz MuJoCo 力矩物理步进下运行 100 Hz 三级严格优先级分层二次规划（HQP），检验代数优先级零泄漏与实际物理跟踪残差的差异来源。

---

## 2. 研究动机（Motivation）

在双臂协同搬运或共同操作任务中，机械臂需同时承担两类任务：保持双末端之间的相对位姿/闭链关系（稍有拉扯即可能掉件或产生数百牛顿内力），以及推动物体公共中心沿参考轨迹移动。当单臂关节接近限位或速度上限时，这两个任务会发生不可调和的冲突。工程中常见的做法要么全部塞进加权 QP 目标函数调权，要么上严格优先级 HQP；且仿真评估常混淆“QP 代数求解残差”与“真实物理闭环伺服误差”。

---

## 3. 主要贡献与范围（Contributions）

- **对照实验设计（Algorithm Reproduction & Ablation）**：在完全相同的模型、初始构型、轨迹、关节边界和相对增益下构造同等限速饱和冲突（56.1% vs 56.6% 左臂饱和率），揭示硬等式 QP 与加权 QP 的定量代价交换。
- **动力学闭环与同步口径校正（Engineering & Validation）**：对接 Galaxea R1 双臂 MuJoCo 模型运行三级 HQP + 重力补偿关节伺服，并在日志打包阶段按关节状态重算 `mj_forward` 消除 `mj_step` 单步缓存滞后，严密拆分上层代数残差与下层物理误差。

---

## 4. 方法与原理（Methodology）

### 4.1 相对雅可比与双臂约束 QP

记左右末端世界坐标位置为 $p_L, p_R$，初始相对位移为 $r_0$，公共中心为 $c=(p_L+p_R)/2$。定义相对位姿误差与相对雅可比：

$$
e_r=(p_R-p_L)-r_0,\qquad
J_r=[-J_{p,L}\;J_{p,R}].
$$

- **硬约束侧（`strict`）**：将 $J_r\dot q = -K_r e_r$ 放入线性等式约束，在满足关节边界与相对约束的可行域内最小化公共中心跟踪误差；
- **加权融合侧（`weighted`）**：将相对速度误差 $\|J_r\dot q - v_r\|^2$ 与公共中心跟踪误差按等权（$w_{\mathrm{rel}}=1$）写入目标函数；姿态保持作为独立的软目标（缩放尺度 $0.10\text{ m/rad}$）。

### 4.2 严格三级优先级 HQP（R1 动力学实验）

在 R1 固定底盘（锁死 4 轴躯干，保留左右各 6-DOF 手臂共 12 自由度）上，构建三级严格分层 HQP：
1. **第 1 级**：相对六维位姿任务（6 维）；
2. **第 2 级**：公共六维位姿任务（6 维），通过高优先级等式投影约束在第一级零空间内求解；
3. **第 3 级**：关节姿态偏好（12 维），仅利用前两级未占满的零空间自由度。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart TB
  subgraph kin["实验一：双 Kinova Gen3（14-DOF 速度级 QP 运动学对照）"]
    K1["公共三维轨迹 + 相对位移保持"] --> K2["100 Hz 雅可比复算与 SLSQP 求解"]
    K2 -->|"硬等式 Jr·qdot = vr vs 等权软目标 w = 1"| K3["前向欧拉积分 q[k+1] = q[k] + dt·qdot"]
    K3 --> K4["mj_forward 正运动学统计位置误差（无物理步进）"]
  end
  subgraph dyn["实验二：Galaxea R1 固定底盘双臂（12-DOF HQP 动力学闭环）"]
    D1["双臂 10 cm 往返轨迹 + 零外力导纳参考"] --> D2["100 Hz 严格三级 HQP：相对位姿 > 公共位姿 > 姿态偏好"]
    D2 --> D3["重力补偿 + 关节伺服力矩下发"]
    D3 --> D4["500 Hz mj_step 物理步进 → 从关节日志重算同步正运动学"]
  end
```

---

## 6. 演示与可视化（Demonstration）

主对比视频展示双 Kinova Gen3 场景在左臂 1:10 限速冲突下的行为（画面连线仅标记虚拟相对关系，不代表刚性焊接载荷），R1 视频展示 12-DOF HQP 在真实物理步进下的双臂协同跟踪：

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 4 / 3; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/dual-arm-constraints/r1-hqp.webp" title="R1 固定底盘双臂 HQP 动力学跟踪">
      <source src="/assets/videos/dual-arm-constraints/r1-hqp.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">R1 双臂沿共同目标往返 · MuJoCo 物理步进、关节伺服与速度级严格优先级 HQP</figcaption>
</figure>

---

## 7. 实验结果（Experimental Results）

### 7.1 实验一：双 Kinova Gen3 运动学 QP 对照（100 Hz，12 s / 1200 步）

左臂关节速度上限 `0.06 rad/s`，右臂 `0.60 rad/s`（1 : 10 不对称限速）：

| 指标（1200 步完整统计） | 严格相对等式（`strict`） | 等权加权融合（`weighted`, $w=1$） |
| --- | --- | --- |
| QP 求解成功次数（最大迭代步数） | **1200 / 1200**（61 步） | **1200 / 1200**（68 步） |
| 相对位移误差均值 / 峰值 | **0.011 mm / 0.019 mm** | 2.411 mm / **6.270 mm** |
| 公共中心跟踪误差均值 / 峰值 | 10.33 mm / 27.57 mm | **9.47 mm / 24.59 mm** |
| 速度级相对任务最大残差 $\|J_r\dot q - v_r\|_\infty$ | **$7.09\times 10^{-17}\text{ m/s}$** | $5.04\times 10^{-2}\text{ m/s}$ |
| 左臂关节速度饱和占比 | **56.1%** | **56.6%** |
| 关节位置 / 速度边界违例最大值 | 0 / 0 | 0 / 0 |

### 7.2 实验二：Galaxea R1 固定底盘双臂 HQP 动力学闭环（100 Hz HQP / 500 Hz 物理）

| 统计维度 | 指标项 | 实测数值 |
| --- | --- | --- |
| **上层 HQP 代数层**（800 次求解，0 失败） | 第 1 级（相对位姿）最大残差 | **$2.76\times 10^{-15}$** |
| | 第 2 级（公共位姿）最大残差 | **$1.49\times 10^{-15}$** |
| | 第 3 级（关节姿态偏好）最大残差 | $1.93$（前两级 12 维任务占满 12-DOF 零空间） |
| | 零空间对高优先级最大泄漏范数 | **$5.22\times 10^{-15}$** |
| **下层物理闭环层**（400 个同步 FK 采样点） | 双末端相对位置误差 RMS / 峰值 | **0.170 mm / 0.493 mm** |
| | 左 / 右单臂位置跟踪误差峰值 | **0.254 mm / 0.255 mm** |
| | 左 / 右单臂姿态跟踪误差峰值 | **0.00175 rad / 0.00175 rad**（约 $0.10^\circ$） |
| | 最终回位位置误差（左 / 右） | $0.097\text{ mm} / 0.098\text{ mm}$ |
| | 关节越限 / 执行器饱和 / MuJoCo 警告 | **0 / 0 / 0** |

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **代数残差与积分/伺服误差的区分**：硬约束 QP 的速度残差已达双精度机器零（$7.09\times 10^{-17}\text{ m/s}$），观测到的 `0.019 mm` 源于 `10 ms` 欧拉积分离散与雅可比曲率；而 R1 动力学闭环中 `0.493 mm` 峰值来自 `2 ms` 关节伺服动态响应而非 HQP 松弛。
- **12-DOF 零空间耗尽下的优先级保护**：R1 锁死躯干后左右臂共 12 自由度，前两级共 12 维任务恰好满秩占满可行空间（`nullspace_dimension = 0`）。严格 HQP 自动将低优先级姿态偏好残差（`1.93`）完全让渡，并将高优先级泄漏抑制在 $5.22\times 10^{-15}$。
- **QP 不可行风险与约束冲突**：在更强硬约束或接近奇异位形时，速度级硬等式可能使可行域变空；实际生产控制器常需带高惩罚松弛变量（HQP slack variables）兜底，本对照则特意保持严格等式以检验可解边界。
- **`mj_step` 单步缓存滞后修复**：在打包 R1 数据时发现 `mj_step` 结束后的几何正运动学缓存滞后物理状态一步，因此统一改为基于日志关节状态 `q` 显式调用 `mj_forward` 复算对齐。

---

## 9. 局限性与边界（Limitations）

- **不含物体接触闭链与内力闭环**：本页两组实验聚焦运动学/无外力动力学跟踪，未包含双臂夹持刚体负载时的摩擦约束与内力闭环（含物理闭链搬运与内力控制的系统实验见 [EmbodiedAgent](/projects/embodied-agent/)）。
- **固定底盘与局部轨迹范围**：R1 锁死底盘与躯干，且导纳模式为零外力跟踪场景，不能据此评价外力柔顺响应或全向移动全身控制能力；硬约束可行性仅在测试轨迹内逐周期验证通过。
- **单组权重对照**：Kinova 加权侧采用等权 $w=1$，反映该固定配置下的让步行为，不代表所有调参下加权 QP 的最优表现。

---

## 10. 复现说明（Reproduction）

Kinova 对照（在站内仓库根目录，模型来自 [MuJoCo Menagerie · Kinova Gen3](https://github.com/google-deepmind/mujoco_menagerie/tree/main/kinova_gen3)）：

```bash
python3 scripts/generate_dual_arm_showcase.py --model-root ../dual_arm/models/kinova_gen3
npm run build
```

仅复算数据可加 `--simulate-only`。R1 动力学实验在本地 `dual_compliance` 工程中运行并由 `scripts/sync_dual_arm_dynamics.py` 打包（模型固定自[星海图官方 URDF](https://github.com/userguide-galaxea/URDF/tree/b81c32520b1d1a3b3299df0c038e042001b46ae3/R1)）。公开数据：[metrics.json](/assets/data/dual-arm-constraints/metrics.json)、[trajectory.csv](/assets/data/dual-arm-constraints/trajectory.csv)、[r1-summary.json](/assets/data/dual-arm-constraints/r1-summary.json)、[r1-trajectory.csv](/assets/data/dual-arm-constraints/r1-trajectory.csv)、[r1-provenance.json](/assets/data/dual-arm-constraints/r1-provenance.json)。

---

## 11. 参考文献与延伸阅读（References）

- A. Escande, N. Mansard, P.-B. Wieber. *Hierarchical quadratic programming: Fast online humanoid-robot motion generation*. IJRR, 2014.
- P. Chiacchio et al. *Closed-loop inverse kinematics schemes for constrained redundant manipulators with task space augmentation and task priority strategy*. IJRR, 1991.
- 站内配套推导与相关系统：[双臂 QP 协同控制](/posts/双臂QP协同控制/) · [双臂协同操作](/posts/双臂协同操作/) · [EmbodiedAgent](/projects/embodied-agent/)
