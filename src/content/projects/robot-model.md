---
title: "机器人动力学建模与参数辨识"
titleEn: "Robot Dynamics Modeling & Parameter Identification"
subtitle: "从符号化动力学建模，到激励轨迹设计、闭环数据采集、基参数辨识，再到完整惯性参数恢复"
description: "一套可复用的机械臂动力学建模与参数辨识流程，在 RRR 三轴与 Franka Panda 七轴上完成闭环实验与独立轨迹验证，正在引入 Stribeck 摩擦让仿真条件更贴近实机关节。"
summaryEn: "Reusable symbolic modeling, Fourier excitation design, base-parameter identification, and physically feasible inertia recovery validated on 3-DOF RRR (-93.0% / 14.2x) and 7-DOF Franka Panda (-86.8% / 7.6x) in MuJoCo."
heroImage: "/assets/img/projects/robot_model/cover.webp"
featureVideo:
  src: "/assets/videos/robot-model/validation-showcase.mp4"
  poster: "/assets/img/projects/robot_model/validation-showcase.webp"
  aspectRatio: "16 / 9"
  caption: "Franka 7-DOF 独立验证轨迹同步回放：名义模型误差（红）vs 62 基参数辨识模型误差（青绿），整体力矩 RMSE 下降 86.8%（约 7.6 倍）"
resultFigures:
  - src: "/assets/img/projects/robot_model/franka-validation.webp"
    alt: "Franka 独立验证轨迹上的逐轴力矩预测误差"
    caption: "Franka 独立验证轨迹上的逐轴力矩预测误差（模型预测 vs 实测）。灰底为低速剔除区间，白底为参与评分的样本。"
  - src: "/assets/img/projects/robot_model/franka-inertia-com.webp"
    alt: "Franka 连杆质心：名义模型 / 对象真值 / 恢复结果"
    caption: "惯性参数恢复：各连杆质心（名义模型 / 对象真值 / 恢复结果，用各连杆坐标系表示）。恢复结果整体通过惯量正定与三角不等式检查。"
  - src: "/assets/img/projects/robot_model/franka-base-params.webp"
    alt: "Franka 基参数辨识值与对象真值对照"
    caption: "62 个基参数的辨识值与对象真值逐项对照。"
order: 2
category: "modeling-calibration"
outcomes:
  - "simulation"
  - "open-source"
  - "engineering-application"
evidence: "simulation"
featured: false
role: "独立完成（建模 / 辨识 / 实验 / 文档）"
period: "2026.09 起，持续维护"
status: "已开源"
math: true
metrics:
  - "验证 RMSE 降 86.8%（7.6×）"
  - "基参数 62 / 62 满秩"
  - "回归代码生成提速 29×"
metricsEn:
  - "Franka RMSE −86.8% (7.6×)"
  - "RRR RMSE −93.0% (14.2×)"
  - "62 / 62 Full-Rank Base Params"
  - "29× Faster Regressor Eval"
keywordsEn:
  - "Base-Parameter ID"
  - "Excitation Trajectory"
  - "Inertia Recovery"
  - "Symbolic Codegen"
stack:
  - "Python"
  - "MuJoCo"
  - "SymPy"
  - "SciPy"
  - "NumPy"
highlights:
  - value: "−93.0% (14.2×)"
    label: "RRR 独立验证有效样本力矩 RMSE：0.4964 → 0.0350 N·m"
  - value: "−86.8% (7.6×)"
    label: "Franka 独立验证有效样本力矩 RMSE：0.4354 → 0.0576 N·m"
  - value: "62 / 62 满秩"
    label: "RRR 22/22、Franka 62/62 基参数线性无关"
  - value: "29×"
    label: "Franka 回归矩阵求值，56.4 s → 1.9 s（数值代码生成）"
buttons:
  - label: "源码仓库"
    url: "https://github.com/JiangShangJiu/robot_model"
    icon: "simple-icons:github"
    primary: true
    external: true
  - label: "工程原理文档"
    url: "https://github.com/JiangShangJiu/robot_model/blob/main/docs/principles.md"
    icon: "lucide:book-open"
    external: true
tags:
  - "动力学"
  - "参数辨识"
  - "MuJoCo"
  - "符号计算"
---

## 1. 概述（Overview）

**robot_model** 是一套可复用的机械臂符号动力学建模与参数辨识工程库，打通了「机械臂定义 → 符号逆动力学与基参数化 → 傅里叶激励轨迹设计与闭环筛选 → 延迟对齐与低速剔除 → 最小二乘基参数辨识 → 物理可行完整惯性参数恢复 → 独立轨迹验证」的完整闭环，并已在 **3 轴 RRR** 与 **7 轴 Franka Panda** 上完成 MuJoCo 闭环仿真验证。

---

## 2. 研究动机（Motivation）

机械臂动力学模型中的连杆质量、质心与惯性张量在 CAD 图纸与实际装配之间总存在偏差，同时关节摩擦与电机转子惯量往往未在刚体名义参数中体现。如果直接拿名义参数做重力补偿、前馈控制或无传感器力矩估计，模型误差会直接退化跟踪精度与交互柔顺性。此外，仅在训练集上自验无法发现过拟合，必须设计激励充分的轨迹并在独立轨迹上验证。

---

## 3. 主要贡献与范围（Contributions）

- **工程架构与库实现（Engineering Implementation）**：以层间单向依赖的模块化 Python 库组织，将模型描述、符号推导、激励优化、信号预处理、辨识恢复与仿真器彻底解耦，换用新机型只需新增定义与配置。
- **经典辨识流程复现与改进（Reproduction & Improvement）**：实现 DH / MDH / PoE 统一符号建模、QR 分解最小基参数集合构建、面向执行可行性的多候选激励轨迹闭环筛选、物理可行惯性恢复（正定性与三角不等式约束），以及将回归矩阵求值加速 29 倍的数值代码生成。
- **严格独立验证（Experimental Validation）**：在包含未建模动态（低速摩擦峰、执行器滞后、编码器量化、力矩噪声与外扰）的 MuJoCo 闭环对象上，完成 RRR 与 Franka Panda 的独立轨迹力矩预测对照。

---

## 4. 方法与原理（Methodology）

### 4.1 线性化回归模型与基参数集

刚体动力学可对惯性参数集 $\boldsymbol{\pi}$ 写成线性回归形式，加入粘性/库仑摩擦与简化电机惯量后（Franka 共 62 个基参数，纯刚体项为 43 个）：

$$
\boldsymbol{\tau} = \mathbf{Y}(\mathbf{q}, \dot{\mathbf{q}}, \ddot{\mathbf{q}})\,\boldsymbol{\pi} = \mathbf{Y}_b(\mathbf{q}, \dot{\mathbf{q}}, \ddot{\mathbf{q}})\,\boldsymbol{\pi}_b.
$$

其中 $\boldsymbol{\pi}_b$ 是剔除不可辨识组合后的**最小基参数集**，与完整连杆惯性参数 $\boldsymbol{\pi}$ 之间满足线性映射 $\boldsymbol{\pi}_b = \mathbf{K}\boldsymbol{\pi}$。

### 4.2 激励轨迹设计与闭环筛选

以有限傅里叶级数为参数化形式，先随机搜索候选，再用 SLSQP 优化最小化观测回归矩阵的条件数 $\kappa(\mathbf{W}_b)$。**关键工程原则**：解析条件数低不代表真实闭环可跑通，因此每条候选还需经过闭环试跑，检查跟踪精度、实际加速度是否超限、执行器饱和及有效样本保留率（RRR 的 10 条候选中就有 2 条因实际加速度超限被淘汰）。

### 4.3 数据预处理、低速剔除与完整惯性恢复

采集后的信号依次经过**整数拍延迟补偿**、**零相位低通滤波**、**首尾边缘裁切**与**低速段剔除**（$|\dot{q}|$ 过小时力矩信噪比差，且简单的 $f_c\operatorname{sign}(\dot{q})$ 无法刻画过零附近的 Stribeck 行为；Franka 5000 个采样点中保留 2255 个有效样本）。随后先最小二乘求得 $\hat{\boldsymbol{\pi}}_b$，再结合名义软先验与惯量正定/三角不等式包络恢复物理可行的逐连杆惯性参数 $\hat{\boldsymbol{\pi}}$。

---

## 5. 系统架构（System Architecture）

```text
机器人定义 (DH / MDH / PoE) → 运动学/动力学符号模型 → 基参数回归矩阵生成 (Python / C / LaTeX)
                                                            ↓
                                                傅里叶激励轨迹生成、优化与闭环筛选
                                                            ↓
                                            MuJoCo 闭环跟踪执行 → 原始运动与力矩数据
                                                            ↓
                                            延迟对齐、零相位滤波、周期平均、低速剔除
                                                            ↓
                                           最小二乘基参数辨识 → 可选：物理可行完整惯性恢复
                                                            ↓
                                                    独立验证轨迹评估 → 落盘报告与图表
```

层间保持单向依赖：`data/` 与 `identification/` 不反向依赖仿真器、CLI 或测试，仿真只是数据源的一种实现，以便后续直接接入真机 `MotionData` 采集流。

---

## 6. 演示与可视化（Demonstration）

![Franka 候选激励轨迹筛选](/assets/img/projects/robot_model/franka-screening.webp)
_候选激励轨迹的实测条件数分布与筛选过程。_

![Franka 选中激励轨迹的一个周期](/assets/img/projects/robot_model/franka-trajectory.webp)
_选中的激励轨迹单周期曲线（虚线为关节位置、速度与加速度设计上限）。_

![Franka 验证轨迹逐轴力矩预测误差](/assets/img/projects/robot_model/franka-validation.webp)
_Franka 独立验证轨迹上的逐轴力矩预测误差（模型预测 vs 实测）。灰底为低速剔除区间，白底为参与评分的有效样本。_

![RRR 验证轨迹逐轴力矩预测误差](/assets/img/projects/robot_model/rrr-validation.webp)
_RRR 三轴独立验证轨迹上的逐轴力矩预测误差。_

![Franka 基参数辨识值与对象真值对照](/assets/img/projects/robot_model/franka-base-params.webp)
_62 个基参数的辨识值与对象真值逐项对照。_

![Franka 连杆质心：名义模型 / 对象真值 / 恢复结果](/assets/img/projects/robot_model/franka-inertia-com.webp)
_惯性参数恢复：各连杆质心（名义模型 / 对象真值 / 恢复结果，用各连杆坐标系表示）。恢复结果整体通过惯量正定与三角不等式检查，但逐连杆参数在基参数线性组合下仍不唯一。_

---

## 7. 实验结果（Experimental Results）

下表统计**独立验证轨迹**经统一低速筛选后的有效样本结果（训练与验证轨迹完全分离）：

| 指标 | RRR（3 轴） | Franka Panda（7 轴） |
| --- | --- | --- |
| 基参数秩 | 22 / 22 | 62 / 62 |
| 训练力矩 RMSE（辨识模型） | 0.0143 N·m | 0.0163 N·m（相对 0.13%） |
| 独立验证 RMSE（名义模型） | 0.4964 N·m | 0.4354 N·m |
| 独立验证 RMSE（辨识基参数模型） | **0.0350 N·m** | **0.0576 N·m** |
| **误差下降比例 / 改善倍数** | **−93.0%（14.2×）** | **−86.8%（7.6×）** |
| 基参数相对真值投影误差 | 5.19% | 2.98% |
| 完整惯性恢复模型验证 RMSE | **0.0321 N·m** | **0.0655 N·m** |

在独立验证轨迹的有效样本上，辨识模型相比名义模型将力矩预测 RMSE 在 RRR 上降低了 **93.0%（约 14.2 倍）**，在 Franka Panda 上降低了 **86.8%（约 7.6 倍）**。

Franka 完整惯性参数恢复后的连杆质量对照（单位 kg，总恢复质量 15.937 kg vs 名义 16.062 kg，所有质量与质心均未贴到约束边界）：

| 连杆 | 名义模型 | 对象真值 | 恢复结果 |
| --- | --- | --- | --- |
| 1 | 4.971 | 5.381 | 4.970 |
| 2 | 0.647 | 0.688 | 0.653 |
| 3 | 3.229 | 3.019 | 3.518 |
| 4 | 3.588 | 3.249 | 3.117 |
| 5 | 1.226 | 1.197 | 1.228 |
| 6 | 1.667 | 1.729 | 1.712 |
| 7 | 0.736 | 0.708 | 0.737 |

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **符号求值性能瓶颈**：Franka 的符号回归矩阵直接求值耗时 **56.4 s**；改为生成静态数值代码后降至 **1.9 s（提速约 29 倍）**，并且严格校验 2255 个训练样本与 62 个辨识结果优化前后逐项完全一致。
- **低速摩擦失配与筛选取舍**：对象侧刻意注入了低速摩擦峰与执行器滞后，简单库仑 + 粘性模型在 $|\dot{q}| \approx 0$ 处存在模型失配。当前先用速度阈值剔除低速段保证无偏估计（Franka 保留 2255/5000 点），同时正在扩展 **Stribeck 摩擦**建模以覆盖全样本与低速换向区间。
- **基参数辨识与惯性恢复的精度权衡**：完整惯性恢复使用名义软先验与物理包络（不依赖扰动真值或验证集调参），在 Franka 上以轻微的验证集精度折衷（`0.0576 → 0.0655 N·m`）换取物理可行的全连杆惯量矩阵，可直接写回 URDF/MuJoCo 模型。
- **报告可追溯性**：每次运行均将配置、测量数据、筛选日志、回归产物保存至独立 `outputs/<robot>/<run>/`，图表从同一份数据生成。

---

## 9. 局限性与边界（Limitations）

- **纯 MuJoCo 仿真闭环**：控制增益、摩擦特性、量化与噪声均为仿真假设，项目目前尚未包含实机硬件驱动或真实关节台架标定数据。
- **全样本低速区尚待 Stribeck 落地**：当前报告的 RMSE 均针对剔除低速过零区间后的有效样本；全样本包含低速静止摩擦区间的误差需待 Stribeck 模型并入后重新完整评估。
- **逐连杆惯性不唯一性**：基参数决定可观测子空间，逐连杆质量与惯量存在零空间自由度，受先验影响，力矩预测准确不代表单连杆物理参数被唯一恢复。
- **验证轨迹偶发超限**：RRR 验证轨迹关节 3 曾出现实际加速度达 `7.98 rad/s²`（设计上限 `6 rad/s²`），该记录保留于实验报告中未作隐瞒。

---

## 10. 复现说明（Reproduction）

完整代码、文档、测试与一键实验入口见 GitHub 仓库 <https://github.com/JiangShangJiu/robot_model>（详细原理见 [docs/principles.md](https://github.com/JiangShangJiu/robot_model/blob/main/docs/principles.md)）：

```bash
git clone https://github.com/JiangShangJiu/robot_model.git
cd robot_model
pip install -e ".[dev]"
pytest -q
```

---

## 11. 参考文献与延伸阅读（References）

- M. Gautier, W. Khalil. *Direct calculation of minimum set of inertial parameters of serial robots*. IEEE Transactions on Robotics and Automation, 1990.
- J. Swevers et al. *Optimal robot excitation and identification*. IEEE Transactions on Robotics and Automation, 1997.
- C. Gaz et al. *Dynamic Identification of the Franka Emika Panda Robot With Retrieval of Feasible Parameters Using Penalty-Based Optimization*. IEEE RA-L, 2019.
- 站内配套推导：[机械臂运动学](/posts/机械臂运动学/) → [机械臂动力学](/posts/机械臂动力学/) → [机械臂标定](/posts/机械臂标定/)
