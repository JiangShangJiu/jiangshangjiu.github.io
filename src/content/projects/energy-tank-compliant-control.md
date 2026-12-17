---
title: "基于能量罐的机械臂柔顺控制"
titleEn: "Barrier Energy-Tank Compliant Control (Franka Real Robot)"
subtitle: "使用带障碍函数的能量罐统一处理变阻抗、零空间分层柔顺与自适应力位混合控制中的无源性与稳定性问题，并在 7-DOF Franka Panda 上完成 6 组实机实验。"
description: "我的硕士研究：设计带障碍函数的能量罐和三类柔顺控制器，并在 Franka Panda 上完成实机实验。"
summaryEn: "Master’s research validated on a 7-DOF Franka Panda real robot: barrier-function energy tanks guarantee passivity and energy upper bounds across variable-impedance, hierarchical nullspace, whole-body compliant, and adaptive hybrid force/position controllers."
heroImage: "/assets/img/projects/energy-tank/cover.webp"
featureVideo:
  src: "/assets/videos/energy-tank/loop.mp4"
  poster: "/assets/img/projects/energy-tank/loop.webp"
  caption: "自适应力位混合控制实机录像：曲面打磨中的两次人机交互。"
order: 6
category: "bimanual-compliant"
outcomes:
  - "real-robot"
  - "original-research"
evidence: "hardware"
featured: false
role: "独立完成（理论推导 / 控制器设计 / C++ 实时实现 / Franka 实机实验）"
period: "2021 – 2024"
status: "硕士学位论文 · 2024.05 答辩（实机实验已完成）"
math: true
mermaid: true
metrics:
  - "7-DOF Franka Panda 实机验证"
  - "刚度突变 100 → 1105 N/m 稳态收敛"
  - "三类控制器统一能量罐无源框架"
metricsEn:
  - "7-DOF Franka Panda Hardware"
  - "100 → 1105 N/m Stiffness Jump"
  - "3 Passivity-Preserving Controllers"
keywordsEn:
  - "Barrier Energy Tank"
  - "Variable Impedance"
  - "Nullspace Hierarchy"
  - "Hybrid Force Control"
stack:
  - "C++"
  - "ROS"
  - "libfranka"
  - "柔顺控制"
  - "无源能量罐"
highlights:
  - value: "100 → 1105 N/m"
    label: "变阻抗实机实验中刚度突变：无能量罐时失稳发散，加入后保持稳定"
  - value: "严格有界"
    label: "障碍函数在人机交互持续注入功时把能量罐储能限制在设定上界内"
  - value: "3 类控制器"
    label: "变阻抗、分层零空间柔顺（含全身柔顺）、自适应力位混合控制"
  - value: "6 组实机录像"
    label: "刚度突变、能量上界、推抽屉、分层、全身柔顺与曲面打磨交互实录"
buttons:
  - label: "相关笔记：阻抗控制与力控"
    url: "/posts/阻抗控制与力控/"
    icon: "lucide:book-open"
    primary: true
  - label: "相关笔记：阻抗 / 导纳 / 柔顺对比"
    url: "/posts/阻抗-导纳-柔顺与MIT控制的区别/"
    icon: "lucide:book-open"
  - label: "MuJoCo 消融复现：接触失稳"
    url: "/projects/contact-failure-replay/"
    icon: "lucide:flask-conical"
tags:
  - "柔顺控制"
  - "无源控制"
  - "能量罐"
  - "阻抗控制"
  - "力位混合控制"
  - "冗余机械臂"
---

## 1. 概述（Overview）

本项目为我的硕士学位论文研究工作（2024.05 答辩），针对冗余机械臂交互控制中的**变阻抗能量注入**、**多优先级零空间耦合干扰**以及**力/位混合动态切换**三类核心稳定性难题，提出了**基于障碍函数的能量罐（Barrier-Function Energy Tank）无源控制框架**，设计了三类递进的柔顺控制器，并在 **7-DOF Franka Emika Panda** 真机上基于 C++ / `libfranka` 完成 1 kHz 实时控制验证。

---

## 2. 研究动机（Motivation）

在物理人机交互（pHRI）与接触作业（如推抽屉、曲面打磨）中，机械臂常需在任务进行中动态调高刚度以抵抗外力，或同时兼顾主任务末端跟踪与零空间关节柔顺，甚至在交互触碰与力控打磨之间切换。然而：

- **在线提高刚度（$\dot K(t) > 0$）会直接向闭环系统注入虚拟机械能**，破坏经典定常阻抗控制的无源性，极易诱发接触震荡或发散；
- **标准能量罐（Energy Tank）的储能可能被外部交互持续充高到无界**，一旦突然释放全部储能，仍会造成危险的瞬态高功率输出；
- **分层零空间投影中，高优先级任务的运动可能向低优先级任务注入能量**，需要逐层监控并管理能量交换。

---

## 3. 主要贡献与范围（Contributions）

- **原创理论与控制器设计（Original Research）**：在能量罐动力学中引入**上界障碍函数**，从源头限制人机交互时的储能无界增长；并将该框架统一扩展至（1）变阻抗控制、（2）分层零空间与全身柔顺控制、（3）自适应力位混合控制。
- **C++ 实时实现与真机实验验证（Engineering & Hardware Validation）**：在 ROS + `libfranka` 平台上从零实现全部 1 kHz 力矩级控制器，在 7-DOF Franka Emika Panda 实体机器人上完成 6 组含刚度跳变、人机拖动、推抽屉与曲面打磨交互的对比实验。

---

## 4. 方法与原理（Methodology）

### 4.1 变阻抗与带障碍函数的能量罐

对机械臂末端笛卡尔误差 $\tilde{\mathbf{x}} = \mathbf{x} - \mathbf{x}_d$，传统变阻抗控制律为 $\mathbf{f}_{\mathrm{imp}} = -\mathbf{K}(t)\tilde{\mathbf{x}} - \mathbf{D}(t)\dot{\mathbf{x}}$。当刚度在线增大时，总机械能变化率出现非负定注入项 $\tfrac{1}{2}\tilde{\mathbf{x}}^T\dot{\mathbf{K}}(t)\tilde{\mathbf{x}}$。为此引入虚拟能量罐状态 $x_t$（储能 $T(x_t) = \tfrac{1}{2}x_t^2 \in [T_{\min}, T_{\max}]$）：

$$
\dot{x}_t = \frac{\beta(T)}{x_t}\left(\dot{\mathbf{x}}^T\mathbf{D}(t)\dot{\mathbf{x}}\right) - \frac{\gamma(T)}{x_t}\,w_{\mathrm{active}}(t),
$$

其中：
- **阻尼回收与障碍函数约束 $\beta(T)$**：系统阻尼耗散功率可部分回充能量罐，但当 $T$ 逼近设定上限 $T_{\max}$ 时，障碍因子 $\beta(T) \to 0$，阻断储能继续攀升，彻底解决传统能量罐受人机拖动时储能无界增长的隐患；
- **无源阀门 $\gamma(T) \in [0, 1]$**：当主动刚度增量或力控切换项需要正功（$w_{\mathrm{active}} > 0$）且储能接近下限 $T_{\min}$ 时，阀门平滑收紧，强制系统退回保守基础阻抗，从而保证整体输入-输出严格无源。

### 4.2 零空间分层柔顺与自适应力位混合扩展

- **零空间分层与全身柔顺**：利用动力学一致零空间投影算子隔离主任务与次任务运动，并将各层阻尼耗散与变刚度注入统一接入能量罐监视，实现笛卡尔空间与关节空间同时柔顺交互而不发生内部冲突。
- **自适应力位混合控制**：在曲面跟踪打磨中，根据人机交互力状态自适应调低刚度并退出主动恒力环，交互结束且能量预算安全后平顺恢复刚度与法向力跟踪。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  S["Franka Panda 真机<br/>1 kHz libfranka 关节状态与外力矩观测"] --> H["分层任务 / 阻抗 / 力控计算<br/>变刚度增量 + 零空间投影 + 力控切换"]
  H -->|"主动注入功率 w_active & 阻尼耗散 P_diss"| T["障碍函数能量罐<br/>T ∈ [T_min, T_max], 阀门 γ(T), 障碍 β(T)"]
  T -->|"门控缩放 γ(T)"| M["无源力矩合成<br/>τ_cmd = τ_passive + γ(T)·τ_active + τ_null"]
  M -->|"1 kHz 力矩指令"| S
```

每次实验前机械臂先回到固定初始位形，再以初始笛卡尔位置与关节构型作为平衡点，通过 ROS / C++ 实时线程下发关节力矩指令（不含重力补偿偏置，由 `libfranka` 内部补偿重力与科氏项或显式耦合）。

---

## 6. 演示与可视化（Demonstration）

以下全部为 **7-DOF Franka Emika Panda 真机实测录像**：

### 6.1 变阻抗控制：刚度突变对照（100 → 1105 N/m）

在 $t = 48\text{ s}$ 下发刚度阶跃指令，将 $y, z$ 方向刚度由 `100 N/m` 突变至 `1105 N/m`：无能量罐对照迅速失稳发散，加入能量罐后平稳跟踪且误差大幅收敛。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/variable-impedance.webp" title="基于能量罐的变阻抗控制实验">
      <source src="/assets/videos/energy-tank/variable-impedance.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">变阻抗控制实验：t = 48 s 刚度由 100 → 1105 N/m 突变时系统仍保持稳定（实机录像）。</figcaption>
</figure>

### 6.2 障碍函数对系统能量的上界约束

操作者反复推动机械臂持续输入机械功：无障碍函数时储能持续攀升；引入障碍函数后储能被严格锁定在预设上界之内。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/energy-tank-bound.webp" title="障碍函数对系统能量的约束">
      <source src="/assets/videos/energy-tank/energy-tank-bound.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">能量约束：无障碍函数时能量持续增长，加入障碍函数后被限制在上界内（实机录像）。</figcaption>
</figure>

### 6.3 变阻抗推抽屉任务

机械臂以低柔顺刚度安全接触抽屉把手（初期推不动），随后在能量罐保护下按需提高刚度顺利拉开/推入抽屉。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/push-drawer.webp" title="推抽屉实验">
      <source src="/assets/videos/energy-tank/push-drawer.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">推抽屉实验：低刚度起步建立柔顺接触，按需提高刚度后完成推动（实机录像）。</figcaption>
</figure>

### 6.4 零空间分层柔顺与全身柔顺交互

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/nullspace-hierarchical.webp" title="基于能量罐的分层柔顺控制实验">
      <source src="/assets/videos/energy-tank/nullspace-hierarchical.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">分层（零空间）柔顺控制：多优先级任务同时执行，系统总能量维持在恒定值附近，各层误差按优先级收敛（实机录像）。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/whole-body-impedance.webp" title="Franka Panda 全身柔顺控制实机实验">
      <source src="/assets/videos/energy-tank/whole-body-impedance.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">全身柔顺：操作者分别从笛卡尔空间与关节空间推动机械臂，两空间互不冲突，松手后位置与关节误差均保持有界（实机录像）。</figcaption>
</figure>

### 6.5 自适应力位混合控制：曲面打磨中的两次人机交互

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/energy-tank/adaptive-hybrid-force.webp" title="基于能量罐的自适应力位混合控制实验">
      <source src="/assets/videos/energy-tank/adaptive-hybrid-force.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">自适应力位混合：曲面打磨过程中的两次人机交互，接触时降低刚度保证安全，交互结束后恢复力控与刚度继续作业（实机录像）。</figcaption>
</figure>

---

## 7. 实验结果（Experimental Results）

6 组实机实验全部在 **7-DOF Franka Emika Panda** 真机上完成，定性对照与实测现象汇总如下（具体实验曲线见学位论文与上方录像）：

| 实验项目 | 实验条件与任务 | 无改进基线表现 | 障碍函数能量罐方案表现 |
| --- | --- | --- | --- |
| **变阻抗阶跃** | $t=48\text{ s}$ 时 $y/z$ 刚度 `100 → 1105 N/m` | 发生失稳震荡，位置误差发散 | 全程保持稳定，升刚度后跟踪误差明显减小 |
| **人机拖动储能测试** | 操作者连续外力推拉输入功 | 常规能量罐储能持续增长无上界 | 储能受障碍函数严格限制在设定上限内 |
| **变刚度推抽屉** | 低刚度柔顺接触后逐步提高刚度 | —（纯低刚度推不动 / 高刚度硬撞） | 低刚度起步贴合后平稳升刚度推入到位 |
| **零空间分层柔顺** | 多优先级变阻抗同时运行 | 起始阶段总能量明显上升 | 总能量维持在恒定值附近，按优先级收敛 |
| **全身柔顺交互** | 分别从笛卡尔端与连杆关节端施力 | — | 笛卡尔与关节空间阻抗互不冲突，误差有界 |
| **自适应力位混合打磨** | 曲面跟踪打磨 + 两次人机交互扰动 | 无分层模型时关节角误差累积至逼近奇异点 | 交互时降刚度退力控，结束后恢复打磨且关节角受控 |

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **1 kHz 实时环与 `libfranka` 通信包丢弃敏感性**：在真机调试中，若控制回调内存在阻塞日志或非实时内存分配，很容易触发 `libfranka` 通信异常停机，必须把控制器核心写成无动态分配的轻量矩阵运算。
- **阀门突变引起的力矩尖峰**：若阀门 $\gamma(T)$ 直接按硬阈值 $0/1$ 切换，会导致高频力矩抖振；采用平滑过渡带与障碍函数限制充能速率后，真机力矩指令平滑且未触发关节限力保护。
- **零空间任务与主任务耦合的平衡**：在力位混合曲面打磨任务中，单看末端力控会放任冗余关节漂移至接近奇异位形，通过分层零空间注入关节构型保持有效防止了奇异触发。

---

## 9. 局限性与边界（Limitations）

- **动力学模型精度依赖**：当前阻抗与零空间投影依赖名义动力学模型精度，未在实机上叠加在线自适应参数辨识或神经网络补偿（动力学辨识模块见 [robot_model](/projects/robot-model/)）。
- **阻抗变化律启发式设定**：本框架证明了“只要给定任意时变刚度/力控律就能用能量罐保无源”，但最优变刚度调度策略仍需结合任务感知或人机生理信号进一步研究。
- **已知曲面方程假设**：自适应力位混合打磨依赖预先给定或标定好的工件曲面几何，未知曲面需引入视觉/力觉在线曲面估计。

---

## 10. 复现说明（Reproduction）

- **论文与真机源码说明**：本页面实验运行于校园实验室的 7-DOF Franka Emika Panda 真机及配套 ROS / `libfranka` C++ 控制工程；真机硬件依赖特定实验室设备与未公开的硕士论文附属代码库。
- **公开的仿真对照复现**：为让读者无需真机也能复算能量罐阀门抑制刚度跳变与延时弹跳的核心机制，我在站内补充了完全开源、确定性可复现的 **MuJoCo 1 kHz 消融复现模块**，详见 [接触与力控失败案例的确定性复现](/projects/contact-failure-replay/)。

---

## 11. 参考文献与延伸阅读（References）

- C. Schindlbeck, S. Haddadin. *Unified Passivity-Based Cartesian Force/Impedance Control for Rigid and Flexible Joint Robots via Task-Energy Tanks*. IEEE ICRA, 2015.
- F. Ferraguti, C. Secchi, C. Fantuzzi. *A tank-based approach to impedance control with variable stiffness*. IEEE ICRA, 2013.
- A. Dietrich et al. *Whole-Body Impedance Control of Wheeled Mobile Manipulators*. Autonomous Robots, 2016.
- 站内配套推导与延伸实验：[阻抗控制与力控](/posts/阻抗控制与力控/) · [阻抗 / 导纳 / 柔顺与 MIT 控制的区别](/posts/阻抗-导纳-柔顺与MIT控制的区别/) · [接触与力控失败案例复现](/projects/contact-failure-replay/)
