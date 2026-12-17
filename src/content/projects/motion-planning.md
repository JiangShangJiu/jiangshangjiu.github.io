---
title: "机械臂运动规划"
titleEn: "Manipulator & Multi-Robot Motion Planning"
subtitle: "我在第二份工作中负责的机械臂与多机器人运动规划工程实践，覆盖采样式规划、轨迹优化、时间最优路径参数化与真机执行验证。"
description: "我在工作中做的机械臂运动规划实践，包含采样式规划、轨迹优化、时间最优路径参数化和执行验证。"
summaryEn: "Industrial engineering work on single-arm and multi-robot motion planning: sampling-based planning, path smoothing, kinodynamic time parameterization (TOPP-RA / Ruckig), and simulation/real-robot execution."
heroImage: "/assets/img/projects/motion-planning/cover.webp"
featureVideo:
  src: "/assets/videos/motion-planning/loop.mp4"
  poster: "/assets/img/projects/motion-planning/loop.webp"
  caption: "第二份工作中保存的机械臂与多机器人运动规划演示片段。"
order: 5
category: "kinematics-planning"
outcomes:
  - "real-robot"
  - "simulation"
  - "engineering-application"
evidence: "work-recording"
featured: false
role: "第二份工作 · 运动规划算法工程"
status: "工程应用 · 演示录像"
math: false
mermaid: true
metrics:
  - "采样式规划 · 轨迹平滑优化"
  - "TOPP-RA / Ruckig 时间参数化"
  - "仿真与真机执行验证"
metricsEn:
  - "Sampling-Based Planning"
  - "TOPP-RA / Ruckig Time Param"
  - "Sim & Real-Robot Verified"
keywordsEn:
  - "RRT* Planning"
  - "Trajectory Optimization"
  - "TOPP-RA & Ruckig"
  - "C++ / ROS 2"
stack:
  - "C++"
  - "ROS 2"
  - "运动规划"
  - "轨迹优化"
  - "TOPP-RA / Ruckig"
highlights:
  - value: "C++ / ROS 2"
    label: "面向工程落地的运动规划管线开发与集成"
  - value: "运动学 + 动力学约束"
    label: "同时满足碰撞避障、关节限位、速度/加速度与 jerk 约束"
  - value: "仿真 + 真机"
    label: "完成运动规划输出到仿真与实体机器人的闭环执行验证"
buttons:
  - label: "相关笔记：采样式路径规划"
    url: "/posts/采样式路径规划/"
    icon: "lucide:book-open"
    primary: true
  - label: "相关笔记：Ruckig 原理解析"
    url: "/posts/Ruckig-原理解析/"
    icon: "lucide:book-open"
  - label: "相关笔记：TOPP-RA 原理解析"
    url: "/posts/TOPP-RA-原理解析/"
    icon: "lucide:book-open"
tags:
  - "运动规划"
  - "轨迹优化"
  - "路径参数化"
---

## 1. 概述（Overview）

本条目记录我在第二份工作中主导或核心参与的**机械臂与多机器人运动规划**工程实践。工作重点涵盖从高维构型空间（C-space）无碰撞路径搜索、路径平滑与轨迹优化，到满足关节速度/加速度/加加速度约束的时间最优路径参数化（Time-Optimal Path Parameterization），最终完成仿真与真机闭环执行验证。

---

## 2. 研究动机（Motivation）

在真实工业与多机协作工作单元中，仅靠末端直线插值或纯几何路径规划远远不够：

- 高自由度机械臂在狭窄障碍环境下需要可靠的全局无碰撞搜索；
- 采样式规划输出的折线路径存在冗余拐点，直接下发会导致执行器剧烈抖动；
- 几何路径没有物理时间，必须经过满足速度、加速度、加加速度（jerk）甚至力矩上界的时间参数化，才能平稳运行在真机控制器上。

---

## 3. 主要贡献与范围（Contributions）

- **工程实现与系统集成（Engineering Application）**：在 C++ 与 ROS 2 架构下构建单臂及多机器人运动规划链路，打通环境建模、碰撞检测、采样式路径搜索、后处理平滑与时间参数化模块。
- **约束处理与实验验证（Validation）**：在仿真环境与真实机械臂平台上完成无碰撞轨迹生成、运动学/动力学约束检验与执行回放验证。

---

## 4. 方法与原理（Methodology）

实际工程管线由四个解耦但强约束衔接的阶段组成：

1. **构型空间采样规划**：针对高维自由度采用带目标偏置与双向树的 RRT 系列（RRT-Connect / RRT\*）搜索无碰撞几何路径，结合胶囊体/包围盒碰撞检测规避自碰撞与环境障碍。
2. **路径平滑与快捷键优化**：对原始随机树路径执行 Shortcut 捷径裁剪与 B-Spline / 连续曲率平滑，缩短路径长度并消除尖锐折角，同时复检平滑后路径的连续碰撞安全性。
3. **时间最优路径参数化与在线轨迹生成**：
   - 离线或准在线固定路径采用 **TOPP-RA** 可达性分析，在关节速度、加速度与动力学约束下求取时间最优路径参数 $s(t)$；
   - 在线点对点变目标切换与重规划采用 **Ruckig** 三阶 jerk 受限时间同步轨迹生成，保证位置、速度、加速度连续切换。
4. **多机器人冲突消解**：在多机器人共用工作空间场景下结合时空碰撞校验与协调调度策略，避免交叉作业干涉。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  T["任务目标与环境障碍<br/>(位姿 / 关节目标 + 碰撞场景)"] --> S["采样式路径规划<br/>RRT-Connect / RRT*"]
  S -->|"几何无碰撞折线"| O["路径平滑与捷径裁剪<br/>二次碰撞复检"]
  O -->|"光滑几何路径 q(s)"| P["时间参数化 / 在线轨迹生成<br/>TOPP-RA · Ruckig (v, a, j 约束)"]
  P -->|"时间对齐轨迹 q(t), dq(t), ddq(t)"| E["ROS 2 控制接口<br/>仿真 & 真机执行验证"]
```

---

## 6. 演示与可视化（Demonstration）

下面保留当时在职期间保存的一段完整运动规划演示录像（约 5 分钟），展示机械臂与多机器人协同避障、路径规划与执行过程：

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/motion-planning/planning-demo.webp" title="机械臂运动规划演示">
      <source src="/assets/videos/motion-planning/planning-demo.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">第二份工作期间保存的机械臂与多机器人运动规划演示录像（约 5 分钟）。</figcaption>
</figure>

---

## 7. 实验结果（Experimental Results）

- **验证方式**：在工作项目的仿真环境与真机平台上完成了多组避障搬运与协同轨迹规划执行验证（见上方演示录像）。
- **严谨性说明**：由于原工程代码与离线统计日志属于企业内部资产，本页不补充或推算未经公开核验的规划耗时均值或百分比对比数字；相关算法原理与独立实测基准已整理在站内技术博客中（见第 11 节）。

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **采样耗时与路径质量的平衡**：RRT\* 渐近最优但高维收敛慢，工程中优先使用双向搜索快速找到可行解，再将有限时间预算用于捷径裁剪与平滑，收益比单纯延长随机树迭代更高。
- **平滑后重新撞障风险**：对折线做捷径或样条平滑时，中间插值段可能擦碰尖角障碍物，必须在平滑循环内执行高分辨率连续碰撞复检（CCD / 细分步长检测）。
- **时间参数化边界处的速度震荡**：几何路径曲率突变会导致 TOPP-RA 速度上界骤降，必须在时间参数化前先保证几何曲率连续，或在在线重规划场景切换到 jerk 受限的 Ruckig 轨迹插补。

---

## 9. 局限性与边界（Limitations）

- **企业项目边界**：本条目展示的录像来自过往工业项目实践，受保密规范限制未附带原始企业环境参数、标定日志或基准统计表。
- **动态障碍与交互扩展**：传统采样规划 + 离线时间参数化主要面向静态或半静态已知环境；对于未知接触力或高速移动目标，需要与底层力控（见 [基于能量罐的柔顺控制](/projects/energy-tank-compliant-control/)）及在线重规划框架（见 [EmbodiedAgent](/projects/embodied-agent/)）结合。

---

## 10. 复现说明（Reproduction）

- **非公开源码声明**：本项目源自过往工作中的企业内部工程代码，依据职业保密规范不对外公开仓库与业务数据。
- **公开原理与可复现参考**：相关的核心算法推导、实现要点与开源参考已整理发布在站内系列长文中（`采样式路径规划`、`Ruckig`、`TOPP-RA`、`MAPF`）。

---

## 11. 参考文献与延伸阅读（References）

- S. Karaman, E. Frazzoli. *Sampling-based algorithms for optimal motion planning*. IJRR, 2011.
- H. Pham, Q.-C. Pham. *A New Approach to Time-Optimal Path Parameterization Based on Reachability Analysis (TOPP-RA)*. IEEE T-RO, 2018.
- L. Berscheid, T. Kröger. *Jerk-limited Real-Time Trajectory Generation with Arbitrary Target States (Ruckig)*. RSS 2021.
- 站内配套笔记：[采样式路径规划](/posts/采样式路径规划/) · [Ruckig 原理解析](/posts/Ruckig-原理解析/) · [TOPP-RA 原理解析](/posts/TOPP-RA-原理解析/) · [MAPF 多智能体路径规划](/posts/MAPF多智能体路径规划/)
