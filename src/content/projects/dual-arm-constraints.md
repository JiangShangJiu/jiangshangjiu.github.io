---
title: "双臂协同与相对约束控制"
subtitle: "一侧手臂限速时，公共运动与双手相对位置发生冲突：比较硬约束和加权融合的取舍，再观察真实动力学伺服中的双臂协同。"
description: "双 Kinova Gen3 的速度级 QP 运动学对照，以及 R1 双臂的 MuJoCo 动力学跟踪实验。提供对照视频、逐样本日志与复现入口，分别测量相对约束残差与实际末端误差。"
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
order: 6
evidence: "simulation"
role: "任务建模 / QP 与 HQP 对照 / 可复现展示"
period: "2026.10 起"
status: "运动学对照 + 动力学跟踪 · 视频与日志已发布"
math: true
mermaid: true
metrics:
  - "相对误差峰值：硬约束 0.019 mm / 融合 6.27 mm"
  - "R1 动力学：相对位置误差峰值 0.493 mm"
  - "视频与逐样本日志同步生成"
stack:
  - "Python"
  - "MuJoCo"
  - "SciPy"
  - "二次规划 / HQP"
highlights:
  - value: "0.019 / 6.27 mm"
    label: "Kinova 运动学对照的相对误差峰值（硬等式 vs 融合）"
  - value: "56.1% / 56.6%"
    label: "两组左臂关节速度饱和占比，确认处于同等限速冲突"
  - value: "0.493 mm"
    label: "R1 动力学闭环的相对位置误差峰值（RMS 0.170 mm）"
  - value: "800 / 800"
    label: "R1 动力学实验中三级优先级 HQP 求解成功次数"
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

## 先看什么

两只手沿同一目标运动，其中一侧手臂的关节速度上限较低。公共运动希望两只手尽快到达目标，
相对任务希望两只手之间的位移保持不变。当这两件事不能同时满足时，控制器需要决定谁让步。

主视频使用两个相同的双 Kinova Gen3 场景：**相对等式约束**将双手关系放入硬约束，
**加权融合**将它放入目标函数。模型、初始构型、参考轨迹、关节边界和相对任务增益相同。
画面中的连线只标记双末端的关系，不代表一个通过接触或焊接约束连接的载荷。

为避免把速度级代数性质与伺服动态混为一谈，本页将两组实验拆开呈现与统计：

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

## 运动学对照：任务冲突时谁让步

记左右末端世界坐标位置为 $p_L,p_R$，初始相对位移为 $r_0$，
公共位置为 $c=(p_L+p_R)/2$。本实验的相对误差是

$$
e_r=(p_R-p_L)-r_0,\qquad
J_r=[-J_{p,L}\;J_{p,R}].
$$

硬约束侧每周期满足 $J_r\dot q=-K_r e_r$，在可行域内尽量跟踪公共目标并保持各臂姿态。
融合侧将同一个相对任务的残差放入平方损失，与公共任务等权优化（$w_{\mathrm{rel}}=1$）。
姿态保持是独立的软目标（缩放尺度 $0.10\text{ m/rad}$）；这里的三维相对平移不等同于完整的 $\mathrm{SE}(3)$ 六维相对位姿约束。

两组均为 14 个关节变量，控制周期 **10 ms**、总时长 **12 s**（共 1200 个采样步）。
每个左臂关节速度上限设为 **0.06 rad/s**，右臂为 **0.60 rad/s**（1 : 10 不对称限速），两组采用完全相同的关节位置与速度边界：

| 指标（1200 步完整统计） | 严格相对等式（`strict`） | 等权加权融合（`weighted`, $w=1$） |
| --- | --- | --- |
| QP 求解成功次数（最大迭代步数） | **1200 / 1200**（61 步） | **1200 / 1200**（68 步） |
| 相对位移误差均值 / 峰值 | **0.011 mm / 0.019 mm** | 2.411 mm / **6.270 mm** |
| 公共中心跟踪误差均值 / 峰值 | 10.33 mm / 27.57 mm | **9.47 mm / 24.59 mm** |
| 速度级相对任务最大残差 $\|J_r\dot q - v_r\|_\infty$ | **$7.09\times 10^{-17}\text{ m/s}$** | $5.04\times 10^{-2}\text{ m/s}$ |
| 左臂关节速度饱和占比 | **56.1%** | **56.6%** |
| 关节位置 / 速度边界违例最大值 | 0 / 0 | 0 / 0 |

两组数据对比如上：

- **同等限速压力**：两组左臂前 6 个关节的实测最大角速度均顶到 `0.06 rad/s`，全程超过 **56%** 的关节采样处于限速饱和区，说明冲突并非单侧参数偏置造成。
- **代数残差与积分位置误差的区分**：硬约束侧的速度级等式残差在双精度机器零量级（$7.09\times 10^{-17}\text{ m/s}$），观测到的 **0.019 mm** 位置峰值纯粹来自 `10 ms` 离散前向欧拉积分与雅可比曲率；而加权融合侧的 $0.050\text{ m/s}$ 相对速度偏差是目标函数权衡后的主动让步，累积成 **6.27 mm** 相对拉伸，换来公共中心平均跟踪误差从 10.33 mm 略降到 9.47 mm。
- 这对应本组等权重、限速与轨迹设置，不能推广为所有调参下加权 QP 的上限。

完整配置、依赖版本、模型与脚本指纹见
[metrics.json](/assets/data/dual-arm-constraints/metrics.json)，
逐样本数据见 [trajectory.csv](/assets/data/dual-arm-constraints/trajectory.csv)。

## 动力学跟踪：R1 双臂 HQP

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 4 / 3; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/dual-arm-constraints/r1-hqp.webp" title="R1 固定底盘双臂 HQP 动力学跟踪">
      <source src="/assets/videos/dual-arm-constraints/r1-hqp.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">R1 双臂沿共同目标往返 · MuJoCo 物理步进、关节伺服与速度级严格优先级 HQP</figcaption>
</figure>

该实验使用 Galaxea R1 的固定底盘场景，底盘与四轴躯干锁定，左右各六轴手臂（共 12 个主动自由度）沿公共目标完成 **10 cm** 往返。
控制器采用三级严格优先级 HQP：**相对六维位姿任务（第 1 级）→ 公共六维位姿任务（第 2 级）→ 关节姿态偏好（第 3 级）**；
上层以 **10 ms** 周期生成参考，下层由重力补偿与关节伺服在 **2 ms** MuJoCo 物理步长下闭环执行。这里的导纳模式采用零外力的轨迹跟踪场景，不据此评价外力柔顺响应。

| 统计维度 | 指标项 | 实测数值 |
| --- | --- | --- |
| **上层 HQP 代数层**<br/>（800 次求解，0 失败） | 第 1 级（相对位姿）最大残差 | **$2.76\times 10^{-15}$** |
| | 第 2 级（公共位姿）最大残差 | **$1.49\times 10^{-15}$** |
| | 第 3 级（关节姿态偏好）最大残差 | $1.93$（前两级 12 维任务占满 12-DOF 零空间） |
| | 零空间对高优先级最大泄漏范数 | **$5.22\times 10^{-15}$** |
| **下层物理闭环层**<br/>（400 个同步 FK 采样点） | 双末端相对位置误差 RMS / 峰值 | **0.170 mm / 0.493 mm** |
| | 左 / 右单臂位置跟踪误差峰值 | **0.254 mm / 0.255 mm** |
| | 左 / 右单臂姿态跟踪误差峰值 | **0.00175 rad / 0.00175 rad**（约 $0.10^\circ$） |
| | 最终回位位置误差（左 / 右） | $0.097\text{ mm} / 0.098\text{ mm}$ |
| | 关节越限 / 执行器饱和 / MuJoCo 警告 | **0 / 0 / 0** |

这里有一个值得注意的自由度细节：躯干锁死后双臂共 12 个自由度，第 1 级相对位姿（6 维）与第 2 级公共位姿（6 维）合计正好满秩占满 12 维任务空间（`nullspace_rank = 12, nullspace_dimension = 0`）。严格分层 HQP 因此将前两级残差压在 $10^{-15}$ 机器精度、对高优先级零泄漏，同时让第 3 级姿态偏好完全让路（残差 $1.93$）。而在物理层，实测 **0.493 mm** 的相对误差峰值来自 `2 ms` 力矩伺服动态响应，而非代数求解松弛。

末端位置在打包时由日志中的关节状态 `q` 重新调用 `mj_forward` 计算正运动学，消除了 `mj_step` 后几何缓存相对物理状态可能存在的单步滞后，再与同一时刻的指令目标比较。详见 [R1 运行报告](/assets/data/dual-arm-constraints/r1-summary.json)、
[同步后的轨迹](/assets/data/dual-arm-constraints/r1-trajectory.csv)、
[原始状态日志](/assets/data/dual-arm-constraints/r1-trajectory.npz) 与
[来源和复算口径](/assets/data/dual-arm-constraints/r1-provenance.json)。
R1 动力学实验和 Kinova 运动学对照使用不同模型与控制链路，指标独立解释。

## 实验范围

本页展示固定安装双臂的任务分配与动力学跟踪。两组均不包含两手夹持同一物体的接触闭链。
完整物体接触、夹爪摩擦、内力闭环、躯干和移动底盘协调，以及自碰撞距离约束，
需要各自的实验评测。硬约束可行性逐周期检查，也不能据此推断任意目标轨迹都可行。

双臂任务空间与 QP 的推导见[双臂 QP 协同控制](/posts/双臂QP协同控制/)，
接触与内力问题见[双臂协同操作](/posts/双臂协同操作/)。

## 复现

在本站工程根目录运行，模型目录指向本地 MuJoCo Menagerie 的 Kinova Gen3：

```bash
python3 scripts/generate_dual_arm_showcase.py --model-root ../dual_arm/models/kinova_gen3
npm run build
```

依赖 Python、MuJoCo、NumPy、SciPy、Pillow 和 ffmpeg。Linux 无窗口渲染使用 EGL，
可通过 `MUJOCO_GL=egl` 选择。脚本同时生成发布用 MP4、WebP 封面和实验数据，
首页、成果列表与详情页共用这一组素材。只复算对照数据可加 `--simulate-only`。

R1 实验在本地 `dual_compliance` 工程中运行：

```bash
PYTHONPATH=src MUJOCO_GL=egl python -m dual_compliance.demo \
  --scope dual --controller admittance --scenario track \
  --profile showcase --duration 8 --camera close --render \
  --output /tmp/dual-r1-physical
```

再回到本站根目录，将视频与日志打包到发布目录：

```bash
python3 scripts/sync_dual_arm_dynamics.py --repo ../dual_compliance --artifacts /tmp/dual-r1-physical
```

Kinova 模型来自 [MuJoCo Menagerie · Kinova Gen3](https://github.com/google-deepmind/mujoco_menagerie/tree/main/kinova_gen3)，
遵循 BSD-3-Clause。R1 模型使用[星海图官方 URDF 的固定版本](https://github.com/userguide-galaxea/URDF/tree/b81c32520b1d1a3b3299df0c038e042001b46ae3/R1)。
来源、模型与控制代码指纹随实验数据保存。
