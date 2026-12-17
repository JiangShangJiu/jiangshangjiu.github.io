---
title: "机械臂逆运动学：从机构结构到连续运动"
titleEn: "Manipulator Inverse Kinematics: Closed-Form & Redundant Solvers"
subtitle: "面向 UR5e、Lite 6、iiwa 14 与 Franka Panda 实现闭式与数值逆运动学求解，系统对比离散多解、冗余自运动与连续路径跟踪。"
description: "我为 UR5e、Lite 6、iiwa 14 和 Panda 实现了逆运动学求解，用动画展示离散多解、冗余自运动与末端路径。"
summaryEn: "Closed-form (parallel-axis, spherical-wrist, swivel-angle) and damped-least-squares numerical IK across UR5e, Lite 6, iiwa 14, and Panda: 960/960 pose & limit checks passed, < 0.1 rad continuous path step norms."
heroImage: "/assets/img/projects/inverse-kinematics/portfolio_card.webp"
heroImageAlt: "四台机械臂的逆运动学结构与求解路线"
previewVideos:
  - src: "/assets/videos/inverse-kinematics/path_line_quad.mp4"
    poster: "/assets/img/projects/inverse-kinematics/path_line_quad_first.webp"
    aspectRatio: "12 / 11"
    caption: "直线运动｜四种机械臂沿同一类笛卡尔直线路径运动。"
    title: "直线运动"
  - src: "/assets/videos/inverse-kinematics/path_circle_quad.mp4"
    poster: "/assets/img/projects/inverse-kinematics/path_circle_quad_first.webp"
    aspectRatio: "12 / 11"
    caption: "圆周运动｜四种机械臂沿末端圆轨迹运动。"
    title: "圆周运动"
featureVideo:
  src: "/assets/videos/inverse-kinematics/pose_quad.mp4"
  poster: "/assets/img/projects/inverse-kinematics/pose_quad_first.webp"
  caption: "末端不动，手臂还能怎样变化？四台机械臂的多解与自运动。"
  aspectRatio: "12 / 11"
resultFigures:
  - src: "/assets/img/projects/inverse-kinematics/solutions_quad.webp"
    alt: "四型号各自固定末端位姿的多解对照"
    caption: "六轴的离散候选与七轴的有限冗余采样：每型号各展示两个代表构型。"
  - src: "/assets/img/projects/inverse-kinematics/portfolio_tracking.webp"
    alt: "Panda 路径对照与四台机器人的相邻关节变化"
    caption: "上图对照 Panda 的逐点 IK 与关节插值，下图检查四台机器人的相邻关节变化。"
order: 4
category: "kinematics-planning"
outcomes:
  - "simulation"
  - "open-source"
  - "algorithm-reproduction"
evidence: "simulation"
featured: false
role: "独立开发 · 求解器与可视化"
period: "2026.10"
status: "已开源 · 可复现实验与逐帧检验数据"
metrics:
  - "4 台机构（6R / 7R）· 3 条求解路线"
  - "960 / 960 固定末端位姿与限位通过"
  - "1920 帧路径逐点 < 10⁻⁵ m / rad"
metricsEn:
  - "4 Robots (6R/7R) · 3 Solver Routes"
  - "960 / 960 Pose & Limit Checks"
  - "1920 Path Frames < 10⁻⁵ m/rad"
keywordsEn:
  - "Closed-Form IK"
  - "Redundant Swivel"
  - "Damped Least Squares"
  - "Path Continuity"
stack:
  - "Python"
  - "NumPy"
  - "MuJoCo"
  - "几何 IK"
  - "阻尼最小二乘"
  - "冗余运动学"
highlights:
  - value: "4 台"
    label: "UR5e（平行轴）、Lite 6（球腕）、iiwa 14（SRS 臂型角）、Panda（几何初值+DLS）"
  - value: "960 / 960"
    label: "固定末端动画的位置、姿态与关节限位全部通过（误差 ≤ 1.94×10⁻⁶ m）"
  - value: "1920 / 1920"
    label: "8 条直线与圆周连续路径全部通过 10⁻⁵ m / 10⁻⁵ rad 容差与循环接缝检查"
  - value: "< 0.1 rad"
    label: "直线与圆周路径的相邻关节变化范数（含循环接缝）"
buttons:
  - label: "查看源码"
    url: "https://github.com/JiangShangJiu/ik"
    icon: "simple-icons:github"
    external: true
    primary: true
  - label: "复现与素材发布"
    url: "https://github.com/JiangShangJiu/ik/blob/main/docs/REPRODUCING.md"
    icon: "lucide:terminal"
    external: true
  - label: "逆运动学原理"
    url: "/posts/逆运动学原理/"
    icon: "lucide:book-open"
  - label: "机械臂运动学"
    url: "/posts/机械臂运动学/"
    icon: "lucide:book-open"
tags:
  - "逆运动学"
  - "运动学"
  - "MuJoCo"
  - "闭式解"
math: true
---

## 1. 概述（Overview）

本项目为 **UR5e**、**Lite 6**、**KUKA iiwa 14** 和 **Franka Panda** 四台结构各异的机械臂构建了统一的逆运动学（IK）求解器与 MuJoCo 检验可视化套件，从同一组正运动学与雅可比接口出发，系统展示「六轴离散多解分支」、「七轴冗余自运动」、「奇异位形阻尼修正」与「笛卡尔连续路径跟踪」。

---

## 2. 研究动机（Motivation）

通用数值求解器（如随机重启 DLS）常把不同几何结构的机械臂一视同仁，导致难以获得全部离散解分支，或沿连续笛卡尔轨迹求解时出现构型跳变与奇异点步长爆炸。反过来，若对非球腕、有偏置机构（如 Panda）强行套用理想 SRS 闭式假设，则会直接产生十余厘米级的位置偏差。因此需要结合机构构型特征选型，并对每帧求解做严格的正运动学回代与连续性检验。

---

## 3. 主要贡献与范围（Contributions）

- **多构型求解器实现（Algorithm Reproduction & Engineering）**：实现 UR5e 平行轴闭式解（[Ur5eSolver](https://github.com/JiangShangJiu/ik/blob/main/ik/closedform.py)）、Lite 6 球腕闭式解（[Lite6Solver](https://github.com/JiangShangJiu/ik/blob/main/ik/closedform.py)）、iiwa 14 SRS 臂型角闭式解（[SrsSolver](https://github.com/JiangShangJiu/ik/blob/main/ik/srs.py)），以及 Panda 几何扫描种子 + 完整模型 DLS 数值抛光与固定关节延拓求解。
- **连续性、奇异与限位连通性验证（Experimental Validation）**：构建固定末端自运动（960 帧）、直线/圆周连续路径（1920 帧）、关节插值偏离对比、iiwa 360° 臂型角连通图扫描（1441 角度 / 9414 条合法采样）及近奇异点（99.67% 臂展）更新律对比。

---

## 4. 方法与原理（Methodology）

### 4.1 机构分类与求解路线选型

对 6R 串联机构，**连续三轴共点**（Lite 6 的 J4–J6）或**连续三轴相互平行**（UR5e 的 J2–J4）是 Pieper 准则给出的闭式求解充分条件（条件范围可对照 [IK-Geo](https://arxiv.org/abs/2211.05737)）。

![四台机械臂的关节轴结构与求解路线](/assets/img/projects/inverse-kinematics/portfolio_structure.webp)

- **UR5e（6R 平行轴）**：扣除工具与侧向偏移后由目标末轴方向确定平面方向，用余弦定理求平面 2R 肘上/肘下两解，再恢复腕部旋转：

$$
c_\delta=\frac{\|d\|^2-l_1^2-l_2^2}{2l_1l_2},\qquad
\delta=\pm\arccos c_\delta.
$$

- **Lite 6（6R 球腕）**：腕心 $W=p_d-R_d o_w$ 仅由前三轴决定，剩余旋转在实测腕轴基底做 Z–Y–Z 分解，组合肩/肘/腕 8 组候选。
- **iiwa 14（7R 无偏置 SRS）**：用臂型角 $\psi$ 参数化肘点在肩腕球交线圆上的位置 $E(\psi)=C+\rho(h\cos\psi+v\sin\psi)$。**臂型角是整条手臂的构型参数，不是某一关节角**。

<details>
<summary>肘部圆圆心与半径公式</summary>

两段臂长为 $a,b$，令 $L=\|W-S\|$、$\hat u=(W-S)/L$，则：

$$
x=\frac{a^2+L^2-b^2}{2L},\qquad
C=S+x\hat u,\qquad \rho=\sqrt{a^2-x^2}.
$$

</details>

- **Panda（7R 带约 0.088 m 腕部偏置）**：扫描腕心偏置方向与臂型角构造几何初值，再用带误差平方下降验收、步长限幅和自适应阻尼的数值 DLS 修正。

### 4.2 数值求解、奇异阻尼与连续路径选解

数值修正采用世界坐标系位置差与相对旋转向量：

$$
e(q)=\begin{bmatrix}p_d-p(q)\\ \operatorname{Log}\!\left(R_dR(q)^T\right)^\vee\end{bmatrix},\qquad
\Delta q=J^T\left(JJ^T+\lambda^2I\right)^{-1}e.
$$

伪逆对保留奇异值 $\sigma$ 的增益为 $1/\sigma$，DLS 改为 $\sigma/(\sigma^2+\lambda^2)$，抑制近奇异步长爆炸。连续笛卡尔路径在合法候选集 $\mathcal C_k$ 中按限位内欧氏距离选最邻近解 $q_k=\arg\min_{q\in\mathcal C_k}\|q-q_{k-1}\|_2$，同时检查接缝回环。

---

## 5. 算法架构（Algorithm Architecture）

| 型号 | 自由度 | 机构特征 | 求解路线 | 冗余处理 | 奇异与限位处理 |
| --- | --- | --- | --- | --- | --- |
| **UR5e** | 6 | J2–J4 平行轴 | 平面 2R 闭式解（8 候选） | 无 | 逐候选检查关节限位与近邻连续选支 |
| **Lite 6** | 6 | J4–J6 球腕共点 | 腕心解耦闭式解（8 候选） | 无 | 逐候选检查关节限位与近邻连续选支 |
| **iiwa 14** | 7 | 理想 SRS 球腕 | 臂型角 $\psi$ 闭式解 | 参数化 $\psi$（自运动扫描 / 路径固定 $-0.5\text{ rad}$） | 0.25° 连接图检查限位断链 |
| **Panda** | 7 | 非共点偏置腕（0.088 m） | 几何初值 + 自适应 DLS | 自运动固定 $q_7$ / 路径固定 $q_3=0$ | 自适应 $\lambda$ + 单调误差验收 + 限位校验 |

---

## 6. 演示与可视化（Demonstration）

### 6.1 固定末端位姿多解与自运动（960 帧全检）

<details>
<summary>展开分型号固定末端动画（UR5e / Lite 6 / iiwa 14 / Panda）</summary>

**UR5e · 平行轴闭式解（8 个离散候选直接切换）**

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 8 / 5; padding-bottom: 0;">
    <video controls muted playsinline preload="none" title="UR5e 固定末端的离散闭式解">
      <source src="/assets/videos/inverse-kinematics/pose_ur5e.mp4" type="video/mp4" />
    </video>
  </div>
</figure>

**Lite 6 · 球腕闭式解（8 个离散候选直接切换）**

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 8 / 5; padding-bottom: 0;">
    <video controls muted playsinline preload="none" title="Lite 6 固定末端的球腕闭式解">
      <source src="/assets/videos/inverse-kinematics/pose_lite6.mp4" type="video/mp4" />
    </video>
  </div>
</figure>

**iiwa 14 · 臂型角闭式自运动（$\psi = 6^\circ\text{–}156^\circ$，肘圆半径约 19.75 cm）**

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 8 / 5; padding-bottom: 0;">
    <video controls muted playsinline preload="none" title="iiwa 臂型角闭式自运动">
      <source src="/assets/videos/inverse-kinematics/pose_iiwa14.mp4" type="video/mp4" />
    </video>
  </div>
</figure>

**Panda · 指定 $q_7$ 的数值延拓（每帧 1–5 次 DLS 迭代）**

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 8 / 5; padding-bottom: 0;">
    <video controls muted playsinline preload="none" title="Panda 指定 q7 的 DLS 自运动">
      <source src="/assets/videos/inverse-kinematics/pose_panda.mp4" type="video/mp4" />
    </video>
  </div>
</figure>

</details>

<details>
<summary>四台机械臂的静态多解图集（solutions_quad）</summary>

![四型号各自固定末端位姿的多解总览](/assets/img/projects/inverse-kinematics/solutions_quad.webp)

六轴保留 8 个离散候选；iiwa 从 102 个合法构型中按 45° 选 8 个；Panda 从 50 个局部 $q_7$ 候选中选 8 个（最小限位裕度 0.0567 rad）。记录见 [solution_metrics.json](/assets/data/inverse-kinematics/solution_metrics.json)。

</details>

### 6.2 连续笛卡尔路径跟踪（直线与圆周）

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 12 / 11; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/inverse-kinematics/path_line_quad_first.webp" title="四台机械臂的固定姿态直线跟踪">
      <source src="/assets/videos/inverse-kinematics/path_line_quad.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">直线运动（UR5e/iiwa/Panda 长 1.12 m，Lite 6 长 0.68 m），末端姿态保持恒定。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 12 / 11; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/inverse-kinematics/path_circle_quad_first.webp" title="四台机械臂的固定姿态末端圆周运动">
      <source src="/assets/videos/inverse-kinematics/path_circle_quad.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">圆周运动（半径 40 cm / Lite 6 26 cm），末端朝向固定不变。</figcaption>
</figure>

### 6.3 冗余自运动限位断链分析（iiwa 14）

<figure class="video-embed my-6">
  <div class="video-embed__frame" style="aspect-ratio: 8 / 5; padding-bottom: 0;">
    <video controls muted loop playsinline preload="metadata" poster="/assets/img/projects/inverse-kinematics/swivel_iiwa14_first.webp" title="iiwa 当前解支延拓至限位附近">
      <source src="/assets/videos/inverse-kinematics/swivel_iiwa14.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">前 9 秒沿解支延拓至 172.75°，后 3 秒停于最后合法采样构型（173° 同支超出 J7 下限 0.00272 rad）。</figcaption>
</figure>

![当前 iiwa 目标的候选连接与肘圆水平投影](/assets/img/projects/inverse-kinematics/swivel_feasibility.webp)

---

## 7. 实验结果（Experimental Results）

| 实验套件 | 规模与容差 | 实测通过率 / 误差统计 | 数据来源 |
| --- | --- | --- | --- |
| **固定末端自运动** | 4 段 × 240 帧 = 960 帧（容差 $10^{-5}\text{ m} / 10^{-5}\text{ rad}$） | **960 / 960** 通过；最大位置误差 `1.94×10⁻⁶ m`、姿态误差 `1.08×10⁻⁸ rad`；iiwa/Panda 相邻关节最大步长 `0.0381 / 0.1094 rad` | [pose_metrics.json](/assets/data/inverse-kinematics/pose_metrics.json) |
| **连续直线与圆周路径** | 8 条路径 × 240 帧 = 1920 帧 | **1920 / 1920** 通过；相邻帧与循环接缝关节变化范数均 **< 0.1 rad** | [path_metrics.json](/assets/data/inverse-kinematics/path_metrics.json) |
| **关节插值 vs 逐点 IK** | 4 台 × 48 点短路径 | 关节插值偏离直线达 `4.03 / 3.60 / 13.94 / 6.94 mm`（UR5e/Lite6/iiwa/Panda），逐点 IK 相邻步长 ≤ `0.0320 rad` | [portfolio_metrics.json](/assets/data/inverse-kinematics/portfolio_metrics.json) |
| **iiwa 臂型角连通扫描** | 0°–360° 步长 0.25°（1441 角 / 9414 采样） | 0.15 / 0.30 rad 阈值均未找到整圈连接链；肘圆水平投影包围肩轴（最小距 8.81 mm），J1 需 360° 但限位仅 ±170° | [swivel_metrics.json](/assets/data/inverse-kinematics/swivel_metrics.json) |
| **Panda 初值抛光与近奇异** | 几何初值抛光 + iiwa 99.67% 臂展近奇异 | Panda 初值 `175.8 mm` 经 **5 步** DLS 降至 `9.31×10⁻⁸ m`（限位裕度 44.4°）；近奇异 `solve_numerical` 伪逆 7 步、DLS 8 步收敛，转置法 80 步仍余 `8.37 mm` | [portfolio_metrics.json](/assets/data/inverse-kinematics/portfolio_metrics.json) |

![Panda 的路径对照与四台机械臂的相邻关节变化](/assets/img/projects/inverse-kinematics/portfolio_tracking.webp)
![Panda 同一候选的几何初值与 DLS 修正后构型](/assets/img/projects/inverse-kinematics/portfolio_polish.webp)
![近伸直目标下三种数值更新的误差与步长](/assets/img/projects/inverse-kinematics/portfolio_singularity.webp)

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **肘圆几何存在 ≠ 全局 360° 可行**：在 iiwa 自运动中发现即使每个臂型角都有合法解，连续分支仍可能被单一关节限位截断（本例 J1 只有 340° 行程却需绕肩轴转满 360°，且最近替代分支相距约 `4.43 rad` 无法平滑切换）。
- **混合雅可比尺度与自适应阻尼**：位置（m）与姿态（rad）量纲不同导致雅可比奇异值依赖权重尺度。生产级 `solve_numerical` 结合步长限幅、单调残差下降验收与自适应 $\lambda$ 调度，避免固定阻尼或裸伪逆在奇异邻域发散。
- **严谨避免模 $2\pi$ 隐藏跳变**：连续路径选解严格在限位内实际关节角空间度量邻近距离，防止模 $2\pi$ 等价误判为连续路径。

---

## 9. 局限性与边界（Limitations）

- **纯运动学实验**：当前套件未包含完整连杆自碰撞与环境碰撞检测、时间参数化（速度/加速度/jerk 物理约束）、动力学或真机执行。
- **固定目标验证 vs 全工作空间基准**：本页指标针对特定代表目标与固定种子路径，未统计万次随机可达目标的全局平均耗时与吞吐量。
- **近似零空间投影**：在阻尼伪逆下 $N = I - J^\# J$ 只是近似零空间投影，次级限位/可操作度步仍须经过主任务误差检验。

---

## 10. 复现说明（Reproduction）

源码与完整复现指南见 [JiangShangJiu/ik](https://github.com/JiangShangJiu/ik) 与 [REPRODUCING.md](https://github.com/JiangShangJiu/ik/blob/main/docs/REPRODUCING.md)：

```bash
python -m pip install -e '.[showcase,test]' -c requirements-reproduce.txt
export MUJOCO_MENAGERIE=/path/to/mujoco_menagerie
git clone https://github.com/google-deepmind/mujoco_menagerie.git "$MUJOCO_MENAGERIE"
git -C "$MUJOCO_MENAGERIE" checkout bf756430b615819654b640f321c71ba5c3ebeef8
export MUJOCO_GL=egl
python -m scripts.showcase.build
python -m pytest -q
```

---

## 11. 参考文献与延伸阅读（References）

- A. J. Elias, J. T. Wen. *IK-Geo: Unified Robot Inverse Kinematics Using Subproblem Decomposition*. 2022. [arXiv:2211.05737](https://arxiv.org/abs/2211.05737)
- S. R. Buss. *Introduction to Inverse Kinematics with Jacobian Transpose, Pseudoinverse and Damped Least Squares Methods*. 2004.
- Y. He, S. Liu. *Analytical Inverse Kinematics for Franka Emika Panda — a Geometrical Solver for 7-DOF Manipulators with Unconventional Design*. 2021. [GitHub](https://github.com/ffall007/franka_analytical_ik)
- 站内延伸阅读：[逆运动学原理](/posts/逆运动学原理/) · [机械臂运动学](/posts/机械臂运动学/)
