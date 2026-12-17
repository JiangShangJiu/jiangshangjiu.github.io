---
title: "EmbodiedAgent：双臂自主技能生成与移动双臂统一 TAMP"
titleEn: "EmbodiedAgent: Autonomous Bimanual Skill Synthesis & Mobile Dual-Arm TAMP"
subtitle: "桌面双 Panda 自主诊断技能缺口、以受限 DSL v2 生成双臂协同技能并通过 L0–L3 物理/统计验证；同一 PDDLStream 与 500 Hz 协调控制框架进一步扩展到 17-DOF 全向移动双臂协同搬运与动态流水线。"
description: "开源双臂具身智能与统一 TAMP 系统：30/30 次独立技能生成注册成功，100 场景留出集 92/100（与人工 Oracle 观测同为 92/100，McNemar p=1.0；无协调与单臂 0/100），17-DOF 移动双臂全身 QP p99 延迟 0.21 ms、闭链误差 4.18 mm。"
summaryEn: "Open-source bimanual skill synthesis (DSL v2 + L0–L3 funnel: 30/30 runs, 92/100 holdout matching Oracle observation) and 17-DOF mobile dual-arm unified TAMP with 500 Hz whole-body QP (0.21 ms p99, 4.18 mm closed-chain error)."
heroImage: "/assets/img/projects/embodied-agent/mobile-dual-arm-showcase.webp"
heroImageAlt: "EmbodiedAgent 全向移动双臂（AGV + 2 × Franka Panda）统一 TAMP 协同搬运与动态流水线仿真"
featureVideo:
  src: "/assets/videos/embodied-agent/mobile-dual-arm-showcase.mp4"
  poster: "/assets/img/projects/embodied-agent/mobile-dual-arm-showcase.webp"
  aspectRatio: "16 / 9"
  caption: "AGV + 2 × Franka Panda 17-DOF 全身动力学：自主障碍避让协同搬运与动态流水线异常在线重规划"
previewVideos:
  - src: "/assets/videos/embodied-agent/mobile-dual-arm-showcase.mp4"
    poster: "/assets/img/projects/embodied-agent/mobile-dual-arm-showcase.webp"
    aspectRatio: "16 / 9"
    title: "移动双臂统一 TAMP 演示"
    caption: "AGV + 2 × Panda 17-DOF 全身动力学：自主障碍避让协同搬运与动态流水线异常在线重规划。"
  - src: "/assets/videos/embodied-agent/showcase-m1-m7.mp4"
    poster: "/assets/img/projects/embodied-agent/poster.webp"
    aspectRatio: "16 / 9"
    title: "桌面双臂技能生成与对照"
    caption: "2 × Franka Panda 自主技能生成（DSL v2 + L0–L3 验证）：留出集 92/100，无协调与单臂基线 0/100。"
order: 1
category: "autonomous-systems"
outcomes:
  - "simulation"
  - "open-source"
  - "original-research"
evidence: "simulation"
featured: true
role: "系统架构 / TAMP 与协调控制 / 仿真与评测实现"
period: "2026.11 – 2026.12"
status: "已开源 · 124 项自动化测试与多场景演示视频"
math: true
mermaid: true
metrics:
  - "留出集 92 / 100（Oracle 92 / 100）"
  - "30 / 30 独立技能生成注册"
  - "17-DOF 全身 QP p99 0.21 ms"
  - "闭链搬运误差 4.18 mm / 1.57°"
metricsEn:
  - "Holdout 92 / 100 (Oracle 92 / 100)"
  - "30 / 30 Skill Synthesis Runs"
  - "17-DOF QP p99: 0.21 ms"
  - "4.18 mm / 1.57° Closed-Chain"
keywordsEn:
  - "PDDLStream TAMP"
  - "DSL Skill Synthesis"
  - "17-DOF Whole-Body QP"
  - "500 Hz MuJoCo"
stack:
  - "Python"
  - "MuJoCo"
  - "PDDLStream"
  - "QP / 阻抗控制"
  - "DSL 编译与验证"
  - "500 Hz 实时闭环"
highlights:
  - value: "92 / 100"
    label: "100 场景留出集成功与双臂释放（Oracle 同为 92 / 100，McNemar p = 1.0；无协调与单臂 0 / 100）"
  - value: "30 / 30"
    label: "独立进程零双臂先验启动生成并注册通过，验证前后主场景 state_hash 100% 不变"
  - value: "56 / 60"
    label: "60 场景封印消融集完整系统成功率（无 L3 跌至 31 / 60；无协调 / 单臂 0 / 60）"
  - value: "4.18 mm · 0.21 ms"
    label: "17-DOF 移动双臂闭链搬运最大相对误差与 DAQP 全身 QP p99 求解延迟"
buttons:
  - label: "GitHub 仓库"
    url: "https://github.com/JiangShangJiu/EmbodiedAgent"
    icon: "simple-icons:github"
    external: true
    primary: true
  - label: "笔记：双臂协同操作"
    url: "/posts/双臂协同操作/"
    icon: "lucide:book-open"
  - label: "笔记：双臂 QP 协同控制"
    url: "/posts/双臂QP协同控制/"
    icon: "lucide:book-open"
tags:
  - "仿真"
  - "双臂协同"
  - "具身智能"
  - "任务与运动规划"
  - "二次规划"
---

## 1. 概述（Overview）

**EmbodiedAgent** 是一套面向双臂桌面操作与全向移动双臂工业场景的开源具身操作框架（MuJoCo 500 Hz 物理闭环 + PDDLStream 任务与运动规划）。系统由两个递进部分组成，共同验证「符号规划诊断缺口 → 受限技能合成与物理/统计验证 → 底层协调力控执行」的闭环架构：

1. **桌面双臂自主技能生成（2 × Franka Panda）**：初始技能库仅包含单臂抓放（`Pick` / `Place`）。当面临必须双臂协作的任务（如搬运 0.28 m 宽双把手托盘）时，确定性诊断器首先证明当前域内**符号不可达**，随后引导模型输出受 Schema 约束的 **DSL v2** 技能描述，经 **L0–L3 五级验证漏斗**筛选后注册进规划器，并在 100 个封印留出场景中直接复用。
2. **移动双臂统一 TAMP 扩展（AGV + 2 × Panda，17-DOF）**：在不依赖任何 VLA 策略或硬编码动作序列的前提下，将上述规划与 500 Hz 协调控制架构扩展至全向移动底盘与双臂全身动力学，由同一 `UnifiedMobileTAMPPlanner` 同时解决**杂乱物流协同搬运**与**动态流水线抓取及异常在线重规划**。

---

## 2. 研究动机（Motivation）

现有 LLM / 代码生成式机器人技能框架（如直接生成 Python 控制脚本）在面向双臂闭链与移动全身操作时存在三类典型缺口：

- **越权与不安全生成**：直接输出自由 Python 代码容易绕过关节速度、接触力与碰撞边界，难以区分物理不可行与控制失败。
- **单次成功幻觉**：仅凭单次仿真通过就入库新技能，在质量、摩擦、位姿噪声与镜像布局变化时成功率会急剧坍塌。
- **规划层与协调控制层脱节**：高层规划若忽略双臂相对位姿耦合、内力前馈与底盘/流水线时空约束，执行阶段会出现抓取滑移或不可解冲突。

---

## 3. 主要贡献与范围（Contributions）

- **原创系统设计（Original Research）**：提出「确定性符号缺口诊断 + 受限 DSL v2 技能编译 + L0–L3 隔离物理与 SPRT 统计漏斗」的双臂技能自主注册闭环，并通过 `bwrap --tmpfs` 隔离与 SHA256 封印保障评测无泄漏。
- **系统集成与扩展（System Integration）**：将 PDDLStream 离散规划、SE(2) 清除度感知 A\*、17-DOF 联合 IK/时空采样及 500 Hz DAQP 全身 QP 协调控制器解耦集成至同一移动双臂架构（AST 自动化检查保证规划域不依赖仿真与执行细节）。
- **工程实现与实验验证（Engineering & Validation）**：完成 101 项自动化测试、30 次独立技能生成、100 场景留出集评测、13 条件封印消融（$n=60$）、T2 悬空插接扩展（$n=20$）及移动双臂 2 大场景 4 子项定量评测。

---

## 4. 方法与原理（Methodology）

### 4.1 符号缺口诊断与受限 DSL v2

为防止技能提议器越权下发关节力矩或绕过安全边界，生成器仅允许输出结构化 **DSL v2**（YAML/JSON），由编译器同步产出 **PDDL 算子**、**PDDLStream 采样流**、**15 个执行原语组成的程序**与**验证规则**。所有技能参数强制收紧在全局安全包络之内（全局力上限 50 N、托盘 45 N、自由空间末端速度 0.25 m/s、接触速度 0.10 m/s）。

### 4.2 L0–L3 五级验证漏斗与 SPRT 统计检验

每个候选技能必须依次通过五级漏斗，任意层级失败均产生结构化诊断反馈（最多 5 轮修订）：

| 验证级别 | 检查内容 | 隔离与统计约束 |
| --- | --- | --- |
| **L0 静态检查** | Schema、类型、谓词、arm 绑定、`load_share` 之和为 1、限值越界与目标连通性 | 编译期拦截语法与越限 |
| **L1 几何可行性** | 双臂 IK、闭链 IK、臂-臂碰撞、路径碰撞、物体扫掠碰撞 | 无物理步进快速剪枝 |
| **L2 隔离物理仿真** | 检查接触力、内力、相对位姿、倾角、抓持滑移与禁止接触 | 独立 MuJoCo 环境；主场景 `state_hash` 不变 |
| **L2.5 语义与反例** | 增删效果与观测一致性（precision/recall）及逐前提 near-miss 负测试 | 排除巧合成功 |
| **L3 分布统计检验** | 10 场景反馈 + 序贯概率比检验（SPRT：$H_0=0.80 / H_1=0.90, \alpha=0.05, \beta=0.20$） | 至多 100 场景域随机化 |

为避免评测泄漏，100 场景留出集与 60 场景消融集均采用 SHA256 封印并记录 `ACCESS_LOG.md`；技能生成阶段通过 `bwrap --tmpfs` 在挂载命名空间中隐藏 `oracle_skills/` 与 `holdout/` 目录。

### 4.3 500 Hz 协调控制与 17-DOF 全身 QP 接口

- **桌面双臂协调控制**：下层固定提供相对雅可比约束、物体级阻抗与双侧内力前馈控制，并在检测到抓持滑移超过 5 mm 或过载时触发安全停机。
- **移动双臂 17-DOF 全身 QP**：将 3-DOF 全向 AGV 与 2 × 7-DOF Panda 统一进 17-DOF DAQP 二次规划，协同满足闭链相对位姿、公共搬运轨迹、关节限位与底盘跟踪约束。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  W["世界状态<br/>arm 索引谓词"] --> P["PDDLStream TAMP"]
  P -->|生成计划| C["500 Hz 协调控制<br/>相对雅可比 / 内力 / QP + 安全监控"]
  C --> O["MuJoCo 物理执行"]
  P -->|符号不可达 + proof_chain| D["确定性诊断器"]
  D -->|skill_gap| G["技能提议器<br/>受限 DSL v2"]
  G --> V["L0–L3 五级验证漏斗<br/>静态 / 几何 / 隔离物理 / 语义 / SPRT"]
  V -->|逐级诊断反馈 ≤5 轮| G
  V -->|全部通过| R["版本化技能注册表<br/>新 PDDL 算子 + 采样流"]
  R --> P
```

![EmbodiedAgent 系统架构与验证闭环](/assets/img/projects/embodied-agent/fig1-architecture.webp)
_系统架构总览：上层负责符号规划与技能合成闭环，下层固定提供 500 Hz 相对雅可比、内力前馈与安全停机保护。_

在移动双臂扩展中，同一套 `MOBILE_DUAL_ARM_DOMAIN` 与 `UnifiedMobileTAMPPlanner` 采用三层严格解耦设计：

- **仿真与世界模型层**：全向 AGV + 双 Panda 力矩执行器、运动流水线 Coulomb 牵引物理、几何抓取模式判定（单臂 / 双臂）及 `mjSTATE_INTEGRATION` 确定性快照。
- **离散任务规划层（`domain.py` 严格不导入 `mujoco` / `control` / `execution`）**：统一处理阻塞物清理、单/双臂分配、底盘站位、下游优先时间约束、双臂并行宏动作融合（`parallel_dual_place`）及在线重规划。
- **连续规划与 500 Hz 全身控制层**：SE(2) 清除度感知 A\* 底盘规划、17-DOF 联合 IK 与闭链协同轨迹、流水线工件 Alpha-Beta/Kalman 时空预测；下层由 **17-DOF DAQP 全身 QP 协调器**与阻抗/内力控制器以 500 Hz 闭环执行（`control/mobile_whole_body.py` 与规划/执行层严格解耦，经 AST 自动化测试校验）。
- **机器人 Harness 审计层（`src/embodied_agent/harness/`）**：抽象后端无关的 `RobotObservation` / `PrimitiveExecutor` / `RobotHarness` 协议，每次 `execute_plan` 生成带 `state_id`、`safety_status` 与停止原因的 `ExecutionReceipt` 审计日志，并提供可选固定相机 RGB / 投影与射线反投影通道（`--enable-vision`）及 ROSClaw 守护动作契约适配层（未真机联调）。

---

## 6. 演示与可视化（Demonstration）

### 6.1 桌面双臂技能生成与对照

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/embodied-agent/poster.webp" title="M1–M7 桌面双臂合集演示">
      <source src="/assets/videos/embodied-agent/showcase-m1-m7.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">M1–M7 桌面双臂合集：单臂推回归 + M6 生成技能共持搬运与释放 + 无协调滑移停机 + 单臂失败对照 + T2 悬空插接。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/embodied-agent/t1-generated-release.webp" title="生成技能 bimanual_tray_carry 执行与释放">
      <source src="/assets/videos/embodied-agent/t1-generated-release.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">生成技能 <code>bimanual_tray_carry v0.1.2</code> 实测：内力维持在约 31–35 N，托盘倾角与相对误差受控并稳定完成双臂释放。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/embodied-agent/t1-no-coordination-failure.webp" title="关闭内力与相对位姿协调后的滑移失效对照">
      <source src="/assets/videos/embodied-agent/t1-no-coordination-failure.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">无协调消融对照：关闭内力调节与相对位姿耦合后，抓持滑移迅速突破 5 mm 阈值并触发安全停机。</figcaption>
</figure>

### 6.2 移动双臂统一 TAMP（杂乱物流搬运与动态流水线）

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/embodied-agent/scenario1-cooperative-transport.webp" title="场景一：移动双臂协同搬运">
      <source src="/assets/videos/embodied-agent/scenario1-cooperative-transport.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">场景一（13 步自主规划，求解 1.564 s）：自主移除阻塞托盘位的橙色料箱 → 绕行立柱与隔挡搬运重型蓝料箱 → 对小包裹自动切换单臂抓取。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/embodied-agent/scenario2-dynamic-conveyor.webp" title="场景二：动态流水线上下料与在线重规划">
      <source src="/assets/videos/embodied-agent/scenario2-dynamic-conveyor.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">场景二：前半程静止底盘双臂交替动态抓取 + 缓存台同步并行放置；后半程注入提速异常（0.10 → 0.165 m/s）触发在线重规划，切换底盘行进间追捕抓取（v_base == v_belt）并完成工位上下料。</figcaption>
</figure>

---

## 7. 实验结果（Experimental Results）

### 7.1 桌面双臂自主技能生成、留出集与 13 条件消融

- **自主技能生成（M6，30 次独立运行）**：从新进程、空双臂技能库启动，**30/30** 均在 5 轮修订预算内生成、通过 L0–L3 并成功执行（平均修订 **3.8 轮**，总耗时 **4,932 s**）；30 次验证前后主场景 `state_hash` 全部保持不变；42 例 / 9 类失败诊断混淆矩阵准确率与 Macro-F1 均为 **1.00**。
- **100 场景封印留出集复用（M7，关闭生成）**：验证分布覆盖质量 $\pm 20\%$、摩擦 $\pm 30\%$、位姿噪声 5 mm、镜像布局与控制延迟。

| 实验条件 | 任务成功 | 双臂释放 | Wilson 95% CI | 安全停机 | 关键观测 |
| --- | --- | --- | --- | --- | --- |
| **生成技能（含 Release）** | **92 / 100** | **92 / 100** | `[0.850, 0.959]` | 4 | 与人工 Oracle 观测次数同为 92/100（配对 McNemar $p = 1.0$，未检出显著差异） |
| 人工 Oracle | **92 / 100** | 92 / 100 | `[0.850, 0.959]` | 4 | 协调条件平均内力 **31.20 N** |
| 生成技能（仅共持，无 Release） | 91 / 100 | 0 / 100 | `[0.838, 0.952]` | 4 | 严格释放判据下无法完成放置交接 |
| 无协调（关闭内力与相对耦合） | **0 / 100** | 0 / 100 | `[0.000, 0.037]` | 97 | 真实抓持滑移平均 **4.25 mm**（峰值 5.36 mm），平均内力仅 9.40 N |
| 单臂基线 | **0 / 100** | 0 / 100 | `[0.000, 0.037]` | 50 | 单侧抓取力矩导致倾角超限，无法离开桌面 |

![M7 留出集成功率与物理遥测分布](/assets/img/projects/embodied-agent/fig3-holdout-and-telemetry.webp)
_留出集统计与遥测对比：生成技能与人工 Oracle 同为 92/100（配对 McNemar $p = 1.0$，未检出差异；需注意这不构成正式等效性检验）。相比无协调与单臂基线（0/100），Holm 校正 McNemar 检验 $p = 2.83\times 10^{-27}$。_

- **独立封印消融集（$n = 60$）与扩展任务 T2（$n = 20$）**：在 13 条件消融中，完整系统成功 **56/60**（Oracle 观测亦为 56/60，配对 McNemar $p=1.00$，未检出显著差异）；去掉 L3 分布验证后成功率骤降至 **31/60**（$p = 1.67\times 10^{-6}$）；独立双臂、无内力调节、顺序双臂、单臂、无持久化、仅检索、Code-as-Policies 等基线均为 **0/60**。在扩展任务 **T2（一臂扶持悬空带槽容器、另一臂插销）** 中，开启 `MaintainConstraint` 相对位姿保持取得 **17/20**，关闭则 **0/20**（McNemar $p = 1.53\times 10^{-5}$）。

![13 条件消融矩阵与 T2 对照](/assets/img/projects/embodied-agent/fig2-ablation-matrix.webp)
_消融矩阵与 T2 插接对照：验证了 DSL 约束、L3 分布筛选与底层协调控制的各自必要性。_

### 7.2 移动双臂统一 TAMP 定量评测（17-DOF）

| 场景与测试子项 | TAMP 求解耗时 | 规划步数 / 关键动作 | 实测 500 Hz 物理与计算指标 | 安全停机 |
| --- | --- | --- | --- | --- |
| **场景一：协同搬运** | `1.564 s` | 13 步（含阻塞清理 + 双臂闭链搬运 + 单臂分拣） | 最大料箱倾角 **1.566°**；闭链相对误差 **4.176 mm**；QP `p99 = 0.21 ms` | `0` |
| **场景一：目标变更对照** | `0.443 s` | 自动重生成全新 8 步计划（不触碰无关阻塞箱） | 最大料箱倾角 **1.554°**；闭链相对误差 **4.321 mm** | `0` |
| **场景二 A：静止交替 + 并行放置** | `0.736 s` | 9 步（左/右臂交替动态抓取 + `parallel_dual_place` + 工位转运） | 自动合并双臂并行放置 `parallelized_pairs = 1`，仿真时长 `37.89 s` | `0` |
| **场景二 B：提速异常在线重规划** | 实时触发 | $t = 4.882\text{ s}$ 捕获 `belt_speed_exceeds_stationary_limit`，切换 `dyn_pick_moving` | 行进间底盘速度匹配传送带完成抓取，并将工位工件回放至流水线 | `0` |

![移动双臂轨迹规划与 500 Hz 遥测 4 联图](/assets/img/projects/embodied-agent/mobile-planning-telemetry.webp)
_4 联定量分析：SE(2) 避障轨迹、料箱倾角与闭链误差曲线、动态追捕时空轨迹，以及 TAMP 求解与 17-DOF QP 延迟分布。_

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **如何防止技能生成越权与评测污染**：若直接生成任意控制代码，测试与验证很容易混用或泄漏 Oracle 逻辑。系统采用受限 **DSL v2** 作为唯一输出格式，在挂载命名空间内屏蔽 `oracle_skills/` 与 `holdout/`，并在 L2 隔离仿真前后校验主场景 `state_hash`。
- **统计漏斗的必要性**：消融实验表明，去掉 **L3（SPRT + 域随机化）** 后留出/消融成功数从 `56/60` 骤降至 `31/60`。许多候选技能只在名义摩擦或单一位姿下侥幸成功，必须靠序贯统计检验过滤。
- **流水线提速异常的规划-控制分工**：当流水线由 `0.10 m/s` 提速至 `0.165 m/s` 时，静止底盘无法在可控窗口内完成动态抓取。系统选择在执行监控层捕获 `belt_speed_exceeds_stationary_limit`，回退至规划器重新生成底盘同步追捕抓取（`dyn_pick_moving`），而不是在底层硬撑。
- **统计解释的严谨性**：在 $n=100$ 留出集与 $n=60$ 消融集上，生成技能与人工 Oracle 的成功次数完全相同（$p=1.0$），仅表示当前样本量下未检出显著差异，而不能直接等同于严谨的等效性证明（TOST）。

---

## 9. 局限性与边界（Limitations）

- **全状态可观测**：桌面与移动场景均直接使用 MuJoCo 物理真值，不包含视觉感知噪声与遮挡，因此成功率反映的是控制与规划框架在理想状态估计下的上界。
- **夹爪力代理**：Menagerie Panda 夹爪单指限力约 1.25 N，远低于真实 Franka Hand（30–70 N）；因此桌面 T1 使用 0.5 kg 托盘代理，T2 将夹爪力放大 8 倍，迁移实机需重新标定夹爪力与摩擦。
- **当前集成边界**：桌面技能合成 v1 面向原子双臂 macro-action；移动双臂已覆盖 17-DOF 全身协同与在线重规划；Harness 层新增的可选视觉通道（`--enable-vision`）仅提供固定相机 RGB 与几何投影/射线反投影，**并非学习式视觉感知栈**；**真实机器人硬件部署、ROSClaw 实机联调及 VLA 策略对接尚未接入**。

---

## 10. 复现说明（Reproduction）

完整源码、配置文件、全部 124 项测试（M1–M7 桌面与 Harness 协议层 + 移动双臂 12 项）及视频渲染脚本位于 [GitHub 仓库](https://github.com/JiangShangJiu/EmbodiedAgent)：

```bash
git clone git@github.com:JiangShangJiu/EmbodiedAgent.git
cd EmbodiedAgent
python3 -m pip install -e ".[dev]"
export MUJOCO_MENAGERIE=/path/to/mujoco_menagerie  # 可选，默认 ~/mujoco/mujoco_menagerie
PYTHONPATH=src python3 -m pytest -q
```

---

## 11. 参考文献与延伸阅读（References）

- C. R. Garrett et al. *PDDLStream: Integrating Symbolic Planners and Blackbox Samplers via Optimistic Adaptive Planning*. ICAPS 2020. [arXiv:1802.08705](https://arxiv.org/abs/1802.08705)
- J. Liang et al. *Code as Policies: Language Model Programs for Embodied Control*. ICRA 2023. [arXiv:2209.07753](https://arxiv.org/abs/2209.07753)
- A. Wald. *Sequential Tests of Statistical Hypotheses*. Annals of Mathematical Statistics, 1945（SPRT 序贯概率比检验）.
- 站内原理与相关项目：[双臂协同操作](/posts/双臂协同操作/) · [双臂 QP 协同控制](/posts/双臂QP协同控制/) · [双臂协同与相对约束控制](/projects/dual-arm-constraints/)
