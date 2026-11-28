---
title: "机械臂运动规划"
subtitle: "我在第二份工作中围绕导轨扩展轴机械臂与自动化实验工站做的避障规划、轨迹平滑与时间参数化实践。"
description: "针对密集实验工站中的导轨滑台 + 多自由度机械臂系统，完成构型空间采样式避障、轨迹优化、时间最优路径参数化与长时连续运行验证。"
heroImage: "/assets/img/projects/motion-planning/cover.webp"
featureVideo:
  src: "/assets/videos/motion-planning/loop.mp4"
  poster: "/assets/img/projects/motion-planning/loop.webp"
  caption: "自动化实验工站：导轨机械臂在反应舱与多孔样品架之间连续无碰撞取放。"
order: 4
role: "第二份工作（运动规划 / 时间参数化 / 工站联调）"
status: "真机工站录像"
metrics:
  - "导轨扩展轴 + 机械臂协同规划"
  - "窄通道避障 · 时间最优参数化"
  - "5 分钟全流程连续工站运行"
stack:
  - "C++"
  - "ROS 2"
  - "运动规划"
  - "轨迹优化"
highlights:
  - value: "导轨 + 机械臂"
    label: "扩展自由度联合构型空间下的跨工位无碰撞规划"
  - value: "~5 min 连续实录"
    label: "前排样品盘与左侧加样/反应舱多轮循环转运验证"
tags:
  - "运动规划"
  - "轨迹优化"
  - "路径参数化"
buttons:
  - label: "相关笔记：采样式路径规划"
    url: "/posts/采样式路径规划/"
    icon: "lucide:book-open"
    primary: true
  - label: "相关笔记：TOPP-RA 原理"
    url: "/posts/TOPP-RA-原理解析/"
    icon: "lucide:book-open"
  - label: "相关笔记：Ruckig 在线轨迹"
    url: "/posts/Ruckig-原理解析/"
    icon: "lucide:book-open"
---

我第二份工作的主要方向是机械臂与多工位自动化系统的运动规划，涉及构型空间采样式避障、路径平滑优化以及速度/加速度约束下的时间最优路径参数化，并在仿真与真实工站上完成连续执行验证。

## 工站场景与规划执行链路

下方录像是一套**实验室自动化样品处理工站**：多自由度机械臂安装在水平直线导轨滑台上，需要在前排多个多孔试管/样品架与左侧带透明防护罩的多联反应/加样舱之间循环转运样品容器。这类工站对规划器的要求很具体：

1. **导轨扩展轴与手臂联合规划**：单靠固定基座工作空间无法覆盖整排样品盘与左侧反应舱，必须将导轨平移轴与机械臂关节统一纳入构型空间，协调长距离横移与局部进舱姿态。
2. **紧凑包络与窄开口无碰撞进出**：左侧工位上方有排风管与防护罩立柱，进出加样位时夹爪与容器需要保持竖直姿态裕度，避免擦碰舱壁或邻近孔位试剂瓶。
3. **路径平滑与时间最优参数化**：采样式规划给出的折线路径直接执行会出现频繁加减速停顿；经过折线捷径平滑（shortcutting）后，再在关节速度、加速度与加加速度边界下做时间参数化，兼顾节拍效率与装液容器的平稳搬运。

## 连续运行演示录像

下面保留的是一段约 **5 分 09 秒**的工站连续运行实录（左前侧笔记本屏幕同步显示上位机任务队列与工位状态）：

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/motion-planning/planning-demo.webp" title="自动化实验工站导轨机械臂连续运动规划演示">
      <source src="/assets/videos/motion-planning/planning-demo.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">实验室自动化工站实录：导轨滑台与机械臂协同，在样品架与左侧反应舱之间连续执行无碰撞抓放转运。</figcaption>
</figure>

## 配套原理解析笔记

围绕这部分工程实践背后的核心算法，我在博客中整理了四篇完整推导笔记：

- [采样式路径规划](/posts/采样式路径规划/)：PRM / RRT / RRT-Connect / RRT* 的采样扩展、碰撞检测与渐近最优性；
- [TOPP-RA 原理解析](/posts/TOPP-RA-原理解析/)：基于可达性分析的二阶约束时间最优路径参数化；
- [Ruckig 原理解析](/posts/Ruckig-原理解析/)：三阶（Jerk 受限）任意初末状态在线时间最优轨迹生成；
- [MAPF 多智能体路径规划](/posts/MAPF多智能体路径规划/)：CBS 等多机器人离散/连续时空协同规划方法。
