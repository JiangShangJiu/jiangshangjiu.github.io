---
title: 关于
description: 孔乙己（机器人运动控制与具身智能工程师）：教育背景、工程经历、研究方向与个人品牌。
showInNav: false
---

你好，我是**孔乙己**，聚焦于 **机器人运动控制与具身智能（Robotics Motion Control & Embodied Intelligence）** 方向的算法与系统工程师。

本主页围绕从机器人本体建模、运动规划与控制，到具身智能与自主任务执行构建完整技术展示：[成果](/projects/) 收录 10 项工程与可复现仿真项目，[研究](/research/) 持续追踪上半身操作经典与前沿文献，[博客](/blog/) 记录 31 篇数学推导与工程落地长文，[在线简历](/cv/)（[English CV](/en/cv/)）提供结构化履历与打印导出。

## 教育背景

- **广东工业大学 · 硕士研究生**（2021 – 2024）
  - 硕士学位论文：《基于能量罐的机械臂柔顺控制》（2024 年 5 月答辩）
  - 独立完成变阻抗、零空间分层与自适应力位混合三类无源柔顺控制器设计，并在 7-DOF Franka Emika Panda 上基于 C++ / ROS / `libfranka` 完成 1 kHz 实时控制与 6 组真机交互实验。

## 职业经历与代表性工程经验

- **第二份工作 · 机械臂与多机器人运动规划**
  - 负责 C++ / ROS 2 环境下的采样式路径规划（RRT 家族）、轨迹优化与时间最优路径参数化（TOPP-RA / Ruckig），并完成仿真与真机执行验证（见 [机械臂运动规划](/projects/motion-planning/)）。
- **第一份工作 · VLA 真机操作与问题定位**
  - 围绕视觉-语言-动作（VLA）与模仿学习策略开展真机推理部署、长序列闭环验证及推理-执行链路故障定位（见 [VLA 机器人操作](/projects/vla-robot-operation/)）。
- **独立开源与可复现系统建设**
  - 开源维护 [EmbodiedAgent](https://github.com/JiangShangJiu/EmbodiedAgent)（双臂自主技能生成与 17-DOF 移动双臂统一 TAMP）、[robot_model](https://github.com/JiangShangJiu/robot_model)（动力学参数辨识与惯性恢复）与 [ik](https://github.com/JiangShangJiu/ik)（四构型机械臂逆解套件），以及标定、接触力控消融、双臂约束 QP/HQP 和 VLA 安全桥接等公开 MuJoCo 基准。

## 技术研究方向

1. **Robot Modeling & Calibration**：符号动力学推导、激励轨迹优化、基参数辨识与几何/柔顺绝对精度标定。
2. **Kinematics & Motion Planning**：闭式/数值逆运动学、采样式搜索、路径平滑与时间最优参数化。
3. **Bimanual & Compliant Control**：障碍函数能量罐无源柔顺、接触失稳复现与双臂约束 QP / 分层 HQP。
4. **Embodied Intelligence & Autonomous Systems**：VLA 策略桥接护栏、PDDLStream TAMP 与受限 DSL 技能自主合成。
5. **Real-Time Infrastructure**：PREEMPT_RT、EtherCAT / CiA402、ROS 2 实时性与 C++ 并发无锁编程。

## 关于「孔乙己」这个品牌名称

“孔乙己”是我长期使用的个人网名与站点品牌。原本副标题里的那段文学化自嘲，留在这里作为一种轻松注脚：

> 初从文，三年不中；后习武，校场发一矢，中鼓吏，逐之出；又从商，一遇骗，二遇盗，三遇匪；遂躬耕，一岁大旱，一岁大涝，一岁飞蝗；乃学医，有所成。自撰一良方，服之，卒。

在具体工程与学术写作上，我坚持**严谨、可复现、不夸大边界**：明确区分原创研究、算法复现、仿真验证与真机实测；先推清数学原理再落实代码与对照实验。

## 联系方式

- 城市：广东 · 深圳
- 邮箱：<laplacehurt@gmail.com>
- GitHub：[JiangShangJiu](https://github.com/JiangShangJiu)
- 在线简历：[中文简历 /cv/](/cv/) · [English CV /en/cv/](/en/cv/)
