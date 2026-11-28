---
title: "VLA 机器人操作"
subtitle: "我在第一份工作中围绕移动单臂与桌面双臂平台做的 VLA 策略部署、真机联调与问题定位。"
description: "涵盖轮式移动单臂跨工位抓放与桌面双臂柔性织物折叠两类真机场景，记录从视觉观测、动作块推理到底层执行的联调实践。"
heroImage: "/assets/img/projects/vla/cover.webp"
featureVideo:
  src: "/assets/videos/vla/loop.mp4"
  poster: "/assets/img/projects/vla/loop.webp"
  caption: "VLA 真机操作片段：跨工位抓放与双臂柔性织物操作。"
order: 3
role: "第一份工作（策略部署 / 真机联调 / 问题定位）"
status: "真机演示录像"
metrics:
  - "轮式移动单臂 + 桌面双臂"
  - "刚体抓放 · 跨工位投放 · 织物折叠"
  - "动作块部署与执行链路排障"
stack:
  - "Python"
  - "PyTorch"
  - "ROS"
  - "VLA"
  - "模仿学习"
highlights:
  - value: "2 类本体"
    label: "轮式升降移动单臂平台与桌面双从臂平台"
  - value: "4 段实录"
    label: "覆盖箱格件搬运、悬挂毛巾跨区投箱与双臂叠布"
tags:
  - "VLA"
  - "模仿学习"
  - "具身智能"
buttons:
  - label: "相关笔记：Pi 系列 VLA 原理"
    url: "/posts/Pi系列VLA原理解析/"
    icon: "lucide:book-open"
    primary: true
  - label: "相关笔记：ACT 与 Diffusion Policy"
    url: "/posts/ACT与DiffusionPolicy原理解析/"
    icon: "lucide:book-open"
  - label: "衍生模块：VLA 桥接执行层"
    url: "/projects/vla-control-bridge/"
    icon: "lucide:shield-check"
---

VLA 真机操作是我第一份工作的主要方向之一。工作重心在「模型推理到真机闭环」这一段：把多视角相机图像与本体关节状态送入策略网络，管理低频动作块（Action Chunk）的下发节拍，并在真实物理交互中定位失败原因。

## 真机闭环链路与重点排查问题

在实际部署中，策略网络本身往往只是链路的一半，相当比例的异常出在观测对齐和执行接口上：

1. **观测与本体状态同步**：多路相机曝光/传输延迟与关节编码器时间戳不一致时，闭环会出现系统性的相位滞后，尤其在移动底盘转向或手臂快速接近目标时容易抓空。
2. **动作块边界平滑与限幅**：VLA / Diffusion / ACT 类模型按块输出未来若干步动作，相邻两次推理结果在切换时刻常有跳变；直接下发会引起舵机/关节力矩冲击，因此需要在下发侧做插值衔接与速度限幅（后来我将这一层独立抽出来做成了可故障注入评测的 [VLA 到低层控制的桥接执行层](/projects/vla-control-bridge/)）。
3. **柔性物体与长程移动容错**：毛巾等柔性织物状态维度高、易遮挡夹爪；移动操作则需要协调底盘停靠位姿误差对上肢工作空间的影响。

## 四段真机演示录像

### 1. 移动操作：箱格件连续抓放与台面摆放

轮式移动底盘搭载立柱机械臂与二指平行夹爪，从左侧纸箱上方依次抓取红色、紫色镂空箱格件，转身移动并摆放到带定位标记的目标台面（约 1 分 17 秒）。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-1.webp" title="移动单臂箱格件连续抓放转移">
      <source src="/assets/videos/vla/vla-demo-1.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">移动单臂平台：依次抓取红、紫两色塑料箱格件并转移至目标台面。</figcaption>
</figure>

### 2. 桌面双臂：柔性毛巾自主对折与重新铺平

桌面双从臂系统（俯视相机观测，左右双臂协同）在无人工干预下捏持蓝色毛巾边角完成对折，随后再次抓取折边将其展开恢复平铺状态（约 2 分钟）。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-2.webp" title="桌面双臂柔性毛巾对折与展开">
      <source src="/assets/videos/vla/vla-demo-2.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">桌面双从臂：在俯视视觉反馈下完成蓝色毛巾的对折与展开铺平。</figcaption>
</figure>

### 3. 跨工位移动操作：抓取椅上悬挂织物并移动投箱

移动操作平台先从办公椅靠背与扶手处抓取悬挂的毛巾，随后驱动轮式底盘跨区域移动至纸箱工位，将织物准确投入开口纸箱（约 1 分 05 秒）。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-3.webp" title="移动操作平台抓取椅上毛巾并跨工位投箱">
      <source src="/assets/videos/vla/vla-demo-3.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">跨工位移动操作：从座椅抓取毛巾 → 底盘移动转向 → 投放至纸箱。</figcaption>
</figure>

### 4. 桌面双臂近景：多色方巾连续协同折叠

近景俯拍视角下，左右从臂协同捏起桌面方巾同侧两角（依次演示蓝色与黄色方巾），配合抬升、前送与松爪动作完成规整对折（约 26 秒）。

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-4.webp" title="桌面双臂近景协同折叠多色方巾">
      <source src="/assets/videos/vla/vla-demo-4.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">双臂近景俯拍：左右夹爪协同捏角，连续完成蓝、黄两块方巾的对折操作。</figcaption>
</figure>

## 我整理的相关笔记

我把与这部分工作相关的模型原理与数据范式整理成了三篇长文笔记：

- [Pi 系列 VLA 原理解析](/posts/Pi系列VLA原理解析/)：模型架构、流匹配动作头与训练范式；
- [ACT 与 Diffusion Policy 原理解析](/posts/ACT与DiffusionPolicy原理解析/)：动作分块（Action Chunking）与扩散策略的两类核心机制；
- [具身智能数据获取的演进](/posts/具身智能数据获取的演进/)：从主从遥操作、手持夹爪到跨本体数据聚合。
