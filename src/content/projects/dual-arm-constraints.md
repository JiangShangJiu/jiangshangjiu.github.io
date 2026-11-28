---
title: "双臂协同与相对约束控制"
subtitle: "一侧手臂限速时，公共运动与双手相对位置发生冲突：比较硬约束和加权融合的取舍，再观察真实动力学伺服中的双臂协同。"
description: "双 Kinova Gen3 的速度级 QP 运动学对照，以及 R1 双臂的 MuJoCo 动力学跟踪实验。提供对照视频、逐样本日志与复现入口，分别测量相对约束残差与实际末端误差。"
heroImage: "/assets/img/projects/dual-arm-constraints/poster.webp"
featureVideo:
  src: "/assets/videos/dual-arm-constraints/dual-arm-comparison.mp4"
  poster: "/assets/img/projects/dual-arm-constraints/poster.webp"
  aspectRatio: "16 / 9"
  caption: "双七轴 QP 运动学对照 · 同一目标、相同限速 · 连线表示虚拟双手关系"
order: 8
role: "任务建模 / QP 对照 / 可复现展示"
period: "2026.10 起"
status: "运动学对照 + 动力学跟踪 · 视频与日志已发布"
math: true
metrics:
  - "相对误差峰值：硬约束 0.019 mm / 融合 6.27 mm"
  - "R1 动力学：相对位置误差峰值 0.493 mm"
  - "视频与逐样本日志同步生成"
stack:
  - "Python"
  - "MuJoCo"
  - "SciPy"
  - "二次规划"
highlights:
  - value: "0.019 / 6.27 mm"
    label: "Kinova 运动学对照的相对误差峰值"
  - value: "0.493 mm"
    label: "R1 动力学跟踪的相对误差峰值"
  - value: "800 / 800"
    label: "R1 动力学实验中 HQP 求解成功次数"
buttons:
  - label: "QP 对照数据"
    url: "/assets/data/dual-arm-constraints/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "相关笔记：双臂 QP 协同控制"
    url: "/posts/双臂QP协同控制/"
    icon: "lucide:book-open"
  - label: "原始仿真工程（需权限）"
    url: "https://cursor.com/codebase/zhang-gemeng/upper-body-sim-demos"
    icon: "lucide:code"
    external: true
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

这是 **MuJoCo 运动学控制回放**：每个控制周期重新计算雅可比、求解 QP、积分关节速度，
再用正运动学得到末端位置。视频和指标都来自这组关节状态，用来观察速度级约束的取舍。
下方另外给出带物理步进与关节伺服的 R1 双臂实验，两组数据分别记录。

## 运动学对照：任务冲突时谁让步

记左右末端世界坐标位置为 $p_L,p_R$，初始相对位移为 $r_0$，
公共位置为 $c=(p_L+p_R)/2$。本实验的相对误差是

$$
e_r=(p_R-p_L)-r_0,\qquad
J_r=[-J_{p,L}\;J_{p,R}].
$$

硬约束侧每周期满足 $J_r\dot q=-K_r e_r$，在可行域内尽量跟踪公共目标并保持各臂姿态。
融合侧将同一个相对任务的残差放入平方损失，与公共任务等权优化。
姿态保持是独立的软目标；这里的三维相对平移不等同于完整的六维刚体相对位姿约束。

两组均为 14 个关节变量，控制周期 **10 ms**、总时长 **12 s**。
每个左臂关节速度上限 **0.06 rad/s**，右臂为 **0.60 rad/s**，两组采用相同限制。
公共目标沿平滑的三维闭合轨迹运动。两组都在求解时施加关节速度与位置边界，
并逐周期记录求解结果和约束残差。

本次运行的相对位置误差峰值为：硬约束侧约 **0.019 mm**，加权融合侧约 **6.27 mm**。
公共目标平均跟踪误差分别约为 **10.33 mm** 和 **9.47 mm**。
硬约束侧通过让出部分公共运动进度保持双手关系；加权融合侧以更大的相对误差换取跟踪进度。
这对应本组等权重、限速与轨迹设置，不能推广为所有加权 QP 的表现。

完整配置、依赖版本、模型与脚本指纹见
[metrics.json](/assets/data/dual-arm-constraints/metrics.json)。
逐样本数据见 [trajectory.csv](/assets/data/dual-arm-constraints/trajectory.csv)，
可复算相对位移误差和公共目标跟踪误差。位置误差来自积分后的正运动学，
与速度级 QP 的等式残差分别统计；有限周期积分仍会产生位置误差。

## 动力学跟踪：R1 双臂 HQP

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 4 / 3; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/dual-arm-constraints/r1-hqp.webp" title="R1 固定底盘双臂 HQP 动力学跟踪">
      <source src="/assets/videos/dual-arm-constraints/r1-hqp.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">R1 双臂沿共同目标往返 · MuJoCo 物理步进、关节伺服与速度级严格优先级 HQP</figcaption>
</figure>

该实验使用 Galaxea R1 的固定底盘场景，躯干锁定，左右各六轴手臂沿公共目标完成 **10 cm** 往返。
相对任务优先于公共任务，关节姿态偏好位于更低优先级。上层生成关节参考，
下层由重力补偿与关节伺服执行；控制周期 **10 ms**，物理步长 **2 ms**。
这里的导纳模式采用零外力的轨迹跟踪场景，不据此评价受力响应。

**8 秒**内完成 **800 次 HQP 求解，失败 0 次**。在 **400 个日志采样点**上，
实测世界系双末端相对位置误差峰值约 **0.493 mm**、RMS 约 **0.170 mm**，
左右单臂位置跟踪误差峰值均不超过 **0.26 mm**。该次运行未记录到关节越限、驱动饱和或 MuJoCo 警告。
末端位置由日志中的关节状态重新计算正运动学，再与同一采样点记录的指令目标比较，不用 QP 代数残差代替。

见 [R1 运行报告](/assets/data/dual-arm-constraints/r1-summary.json)、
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
