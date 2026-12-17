---
title: "机械臂绝对精度标定仿真：几何与柔顺误差辨识"
titleEn: "Manipulator Absolute Accuracy Calibration (Simulation)"
subtitle: "在 MuJoCo 里复现激光跟踪仪标定流程：MDH 误差模型、平行轴可辨识性分析、双负载关节柔顺辨识，以及独立位形上的模型残差补偿验证。"
description: "MuJoCo 6 轴机械臂绝对精度标定仿真：40 个标定位形 + 20 个独立验证位形，三靶标激光跟踪测量，22/24 可辨识方向，双负载辨识关节刚度，仿真位置 RMS 残差 2.14 mm → 0.098 mm。"
summaryEn: "MuJoCo 6-DOF calibration simulation with 3-target laser tracking (40 calib + 20 holdout poses): reveals 22/24 identifiable directions, separates K2–K5 joint compliance via dual-payload differencing, and reduces simulation RMS residual from 2.14 mm to 0.098 mm."
heroImage: "/assets/img/projects/absolute-accuracy-calibration/poster.webp"
heroImageAlt: "MuJoCo 机械臂绝对精度标定前后误差矢量对照"
featureVideo:
  src: "/assets/videos/absolute-accuracy-calibration/demo.mp4"
  poster: "/assets/img/projects/absolute-accuracy-calibration/poster.webp"
  aspectRatio: "16 / 9"
  caption: "15 s 标定前后同步对比（仿真）：同一目标位姿下名义模型 vs 几何+柔顺补偿（0 / 2 / 4 kg 三负载独立验证）"
resultFigures:
  - src: "/assets/img/projects/absolute-accuracy-calibration/validation-error.webp"
    alt: "独立验证位置误差 CDF 与各负载 RMS"
    caption: "2 kg 未标定负载下的位置误差 CDF（左）与三种方法在 0/2/4 kg 下的位置 RMS（右）。"
  - src: "/assets/img/projects/absolute-accuracy-calibration/identifiability-compliance.webp"
    alt: "标定雅可比奇异值谱与关节刚度辨识"
    caption: "缩放标定雅可比的奇异值谱：22/24 个方向可辨识，2 个零空间方向来自平行轴 d 参数规范；右图为 K2–K5 的真值与双负载辨识值。"
order: 3
category: "modeling-calibration"
outcomes:
  - "simulation"
  - "open-source"
  - "algorithm-reproduction"
evidence: "simulation"
featured: false
role: "场景与算法设计 / 仿真实现"
period: "2026.11"
status: "公开仿真实验 · 视频、数据与脚本可复现"
metrics:
  - "仿真 RMS 2.14 → 0.098 mm"
  - "可辨识秩 22 / 24"
  - "40 标定 + 20 独立位形"
  - "0 / 2 / 4 kg 负载外推"
metricsEn:
  - "Sim RMS 2.14 → 0.098 mm"
  - "22 / 24 Identifiable Rank"
  - "40 Calib + 20 Holdout Poses"
  - "0 / 2 / 4 kg Payload Validation"
keywordsEn:
  - "MDH Calibration"
  - "Joint Compliance"
  - "Identifiability SVD"
  - "Laser Tracker Sim"
stack:
  - "Python"
  - "MuJoCo"
  - "NumPy / SciPy"
  - "MDH 运动学"
  - "非线性最小二乘"
  - "激光跟踪测量"
highlights:
  - value: "2.139 → 0.098 mm"
    label: "仿真 0 kg 独立验证位置 RMS 残差：名义模型 → 几何 + 柔顺补偿（−95.4%）"
  - value: "0.103 mm"
    label: "仿真 2 kg 未参与标定负载的位置 RMS；4 kg 标定负载为 0.077 mm"
  - value: "22 / 24"
    label: "缩放标定雅可比的可辨识方向数；2 个零空间方向来自平行轴 d 参数规范"
  - value: "0.075 mm"
    label: "柔顺感知几何拟合的训练残差；同一批数据的刚性几何拟合为 0.368 mm"
buttons:
  - label: "复现指标与判据"
    url: "/assets/data/absolute-accuracy-calibration/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "逐位形验证 CSV"
    url: "/assets/data/absolute-accuracy-calibration/validation.csv"
    icon: "lucide:file-spreadsheet"
  - label: "参数与刚度 CSV"
    url: "/assets/data/absolute-accuracy-calibration/parameters.csv"
    icon: "lucide:table"
  - label: "复现脚本源码"
    url: "https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_calibration_showcase.py"
    icon: "simple-icons:github"
    external: true
  - label: "笔记：机械臂标定"
    url: "/posts/机械臂标定/"
    icon: "lucide:book-open"
tags:
  - "标定"
  - "绝对精度"
  - "MuJoCo"
  - "参数辨识"
  - "柔顺补偿"
math: true
mermaid: true
---

## 1. 概述（Overview）

本项目在 MuJoCo 仿真环境中复现工业 6 轴串联机械臂的激光跟踪仪绝对精度标定全流程（**建模 → 测量 → 可辨识性分析 → 刚度与几何参数辨识 → 补偿 → 独立位形与跨负载验证**），并在同一批带噪测量数据上对「刚性几何标定」与「柔顺感知标定」进行严格消融。

```alert
type: info
title: 仿真标定与真机标定的明确区分
description: 本页所有数据均来自固定种子的 MuJoCo 仿真脚本，并非实机激光跟踪仪计量结果。真实工业机械臂标定后的绝对定位精度通常受热漂移、齿隙、连杆弯曲与编码器非线性的制约（多在 0.1–0.5 mm 量级），仿真中的 0.098 mm 是理想化模型残差，不能直接等同于实机可达精度。
```

---

## 2. 研究动机（Motivation）

工业机械臂的重复定位精度通常可达 ±0.02–0.05 mm，但绝对定位精度（离线编程、视觉引导或多机共享坐标系的首次到达精度）常在 0.5–3 mm 之间。其中约 80–90% 源于几何制造与装配偏差（连杆长度、零位偏置、轴线平行度/垂直度），其余 10–20% 来自非几何因素（关节扭转柔顺、背隙、热漂移等）。若直接用刚性几何模型去拟合多负载数据，几何参数会“吸收”一部分重力下沉变形，导致换用其他负载时误差重新反弹。

---

## 3. 主要贡献与范围（Contributions）

- **经典标定与柔顺解耦流程复现（Algorithm Reproduction）**：完整实现 24 参数 Craig MDH 线性化雅可比、D-最优贪心位形选择、双负载差分关节刚度辨识及 Huber 鲁棒几何拟合。
- **可辨识性与严格消融分析（Analysis & Experimental Validation）**：显式暴露平行轴引起的 2 个零空间规范自由度（22/24 秩），并在完全相同的 80 组带粗大误差测量数据上对比刚性标定与柔顺感知标定，并在未参与标定的 **2 kg** 负载和独立 **20 个位形**上验证外推鲁棒性。

---

## 4. 方法与原理（Methodology）

### 4.1 几何误差模型与平行轴可辨识性

第 $i$ 个关节采用 Craig 修改 DH 变换 $T_i = \mathrm{Tx}(a_{i-1})\,\mathrm{Rx}(\alpha_{i-1})\,\mathrm{Rz}(\theta_i)\,\mathrm{Tz}(d_i)$：

| 关节 $i$ | $a_{i-1}$ / m | $\alpha_{i-1}$ / rad | $d_i$ / m |
| --- | ---: | ---: | ---: |
| 1 | 0 | 0 | 0.1625 |
| 2 | 0 | $\pi/2$ | 0 |
| 3 | −0.425 | 0 | 0 |
| 4 | −0.3922 | 0 | 0.1333 |
| 5 | 0 | $\pi/2$ | 0.0997 |
| 6 | 0 | −$\pi/2$ | 0.0996 |

对 24 个几何参数做一阶线性化 $\Delta \mathbf{p} = \mathbf{J}_\phi(\mathbf{q})\,\Delta\boldsymbol{\phi}$（长度按 1 mm 缩放、角度按 0.01° 缩放），堆叠 40 位形 × 3 靶标构成 $360 \times 24$ 标定雅可比：

- **可辨识秩 22 / 24**：两个零空间方向由 $d_2, d_3, d_4$ 主导，源于关节 2/3/4 轴平行的规范自由度；它们不改变末端预测位姿，也不影响补偿精度。
- 保留子空间**条件数约 256**，最弱方向对应腕部扭转耦合；因此评价标定效果必须看**独立位形残差**而非单一参数恢复值。

### 4.2 双负载差分柔顺辨识与两步补偿

把关节柔顺近似为集总扭转弹簧 $\mathbf{q}_{\text{true}} = \mathbf{q}_{\text{cmd}} + \mathrm{diag}(\boldsymbol{\tau}_g(\mathbf{q}))\,\boldsymbol{\beta}$（$\beta_i = 1/K_i$）。对同一批 40 个位形分别在 0 kg 与 4 kg 下测量并相减，消去几何项得到：

$$
\Delta \mathbf{p}_i = \mathbf{p}_i^{(4\,\mathrm{kg})} - \mathbf{p}_i^{(0\,\mathrm{kg})} = \mathbf{J}(\mathbf{q}_i)\,\mathrm{diag}\!\left(\boldsymbol{\tau}_i^{\mathrm{pay}}\right)\boldsymbol{\beta}.
$$

非负最小二乘求得 $\boldsymbol{\beta}$ 后，将其固定并代入正向模型，用全部 80 组数据以 Huber 损失优化 24 个 MDH 参数。补偿侧同时给出两种等价工程路径：**自研控制器内嵌标定逆解**，以及面向商用封闭控制器的**指令位姿偏置迭代**。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  A["名义 MDH 模型"] --> B["真值模型<br/>几何误差 + 关节柔顺"]
  B --> C["40 位形 × 2 负载 (0/4 kg)<br/>三靶标激光跟踪测量 (+噪声/粗大误差)"]
  C --> D["负载差分辨识<br/>K2–K5 刚度"]
  C --> E["刚性几何标定<br/>消融基线"]
  D --> F["柔顺感知几何标定<br/>(Huber Loss)"]
  E --> G["20 个独立验证位形<br/>0 / 2 / 4 kg 补偿对比"]
  F --> G
```

仿真单元关键配置：UR5e 尺寸级 6R 模型；真实几何误差（连杆 0.1–0.8 mm、零位 0.10–0.22°、轴夹角 0.04–0.12°）；跟踪仪测距噪声 `15 µm + 6 µm/m` 并注入 1% 粗大误差（0.6 mm 量级）；每次访问附带 `0.006°` 不可消除的关节重复性扰动；验证位形与标定位形关节空间距离 `> 0.35 rad`。

---

## 6. 演示与可视化（Demonstration）

![标定雅可比奇异值谱与关节刚度辨识](/assets/img/projects/absolute-accuracy-calibration/identifiability-compliance.webp)
_左：缩放标定雅可比的 24 个奇异值（前 22 个可辨识，后 2 个为零空间）；右：K2–K5 的真值与双负载辨识值（K1/K6 在重力载荷下不可辨识）。_

![独立验证位置误差 CDF 与各负载 RMS](/assets/img/projects/absolute-accuracy-calibration/validation-error.webp)
_左：2 kg 未标定负载下的位置误差 CDF；右：名义模型、刚性标定与几何+柔顺标定在 0/2/4 kg 下的位置 RMS 对照。_

---

## 7. 实验结果（Experimental Results）

### 7.1 关节刚度辨识与训练残差对照

负载差分将层间位移拟合残差从 `0.395 mm` 降至 `0.104 mm`（回归条件数约 `3.4`）：

| 关节 | 真值 $K$ / N·m·rad⁻¹ | 辨识值 $K$ / N·m·rad⁻¹ | 相对误差 |
| --- | ---: | ---: | ---: |
| 2 | 5.00 × 10⁴ | 5.21 × 10⁴ | +4.1% |
| 3 | 3.50 × 10⁴ | 3.09 × 10⁴ | −11.6% |
| 4 | 2.00 × 10⁴ | 1.94 × 10⁴ | −3.2% |
| 5 | 1.20 × 10⁴ | 1.21 × 10⁴ | +0.8% |
| 1 / 6 | 8.00 × 10⁴ / 8.00 × 10³ | — | 重力无力矩，不可辨识 |

同一批 80 组测量数据上，刚性几何标定训练残差 RMS 为 `0.368 mm`，柔顺感知几何标定降至 **`0.075 mm`**。

### 7.2 独立位形与跨负载验证（20 位形 × 3 负载）

| 方法 | 0 kg RMS / max | 2 kg（未标定）RMS / max | 4 kg RMS / max | 姿态 RMS（0 kg） |
| --- | ---: | ---: | ---: | ---: |
| 名义模型 | 2.139 / 4.478 mm | 2.170 / 4.502 mm | 2.204 / 4.599 mm | 0.366° |
| 刚性几何标定 | 0.421 / 0.746 mm | 0.393 / 0.647 mm | 0.478 / 0.928 mm | 0.068° |
| 几何 + 柔顺 | **0.098 / 0.192 mm** | **0.103 / 0.273 mm** | **0.077 / 0.181 mm** | **0.017°** |

- 几何标定拿走大头（`2.139 → 0.421 mm`，降幅 `80.3%`）；柔顺补偿进一步压至 `0.098 mm`（总降幅 `95.4%`）。
- 在未参与标定的 **2 kg** 负载下误差保持 `0.103 mm`，验证了柔顺外推与模型失配条件（未建模 $K_6$ 与粗大误差点）下的鲁棒性。

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **几何与柔顺的强耦合**：若用单次非线性优化同时拟合几何与刚度，两者会互相吸收残差；采用「双负载差分先分离 $\boldsymbol{\beta}$ → 固定 $\boldsymbol{\beta}$ 拟合几何」的两步法有效消除了耦合。
- **测量噪声与粗大误差敏感性**：跟踪仪偶发 1% 粗大误差（0.6 mm）会在 L2 损失下显著拉偏参数估计；切换至 **Huber 损失** 并在独立位形而非训练集上评估，抑制了异常点拖尾。
- **0.1 mm 残余地板的物理拆解**：残余误差由单点激光噪声（约 28 µm）、关节重复性（0.006°）、不可辨识的 $K_6$ 残余柔顺及 Huber 截断后的残余粗差点叠加构成，而非优化未收敛。

---

## 9. 局限性与边界（Limitations）

- **纯仿真环境**：真实机械臂还包含背隙、热漂移、基座/TCP 标定耦合与谐波扭转动力学，实机通常处于 0.1–0.5 mm 区间。
- **K1/K6 不可观测与单质心假设**：竖直轴与工具轴在重力载荷下无力矩，无法靠静态重力负载辨识；2 kg 为单位置负载外推，而非任意偏心载荷分布。
- **非 ISO 9283 标准测试**：验证集为 20 个单次访问位形，未做 ISO 9283 标准的 5 位姿 × 30 次循环重复性测试，且结果源于固定随机数种子。

---

## 10. 复现说明（Reproduction）

```bash
pip install -r scripts/requirements.txt

# 仅复算指标与 CSV（不渲染）
python3 scripts/generate_calibration_showcase.py --simulate-only

# 完整生成视频、封面和结果图
MUJOCO_GL=egl python3 scripts/generate_calibration_showcase.py
python3 scripts/verify_simulations.py
```

公开数据产物（均位于 `/assets/data/absolute-accuracy-calibration/`）：[metrics.json](/assets/data/absolute-accuracy-calibration/metrics.json)、[validation.csv](/assets/data/absolute-accuracy-calibration/validation.csv)、[parameters.csv](/assets/data/absolute-accuracy-calibration/parameters.csv)、`calibration-poses.csv`、`compliance.csv`、`singular-values.csv`，生成源码见 [generate_calibration_showcase.py](https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_calibration_showcase.py)。

---

## 11. 参考文献与延伸阅读（References）

- S. A. Hayati. *Robot Arm Geometric Link Parameter Estimation*. IEEE CDC 1983. [doi:10.1109/CDC.1983.269783](https://doi.org/10.1109/CDC.1983.269783)
- B. W. Mooring, Z. S. Roth, M. R. Driels. *Fundamentals of Manipulator Calibration*. Wiley, 1991.
- C. Dumas et al. *Joint stiffness identification of six-revolute industrial serial robots*. RCIM, 2011. [doi:10.1016/j.rcim.2011.02.003](https://doi.org/10.1016/j.rcim.2011.02.003)
- ISO 9283:1998, *Manipulating industrial robots — Performance criteria and related test methods*.
- 站内延伸阅读：[机械臂标定](/posts/机械臂标定/) · [机器人动力学建模与参数辨识](/projects/robot-model/) · [机械臂逆运动学](/projects/inverse-kinematics/)
