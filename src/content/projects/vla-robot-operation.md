---
title: "VLA 机器人操作"
titleEn: "VLA Real-Robot Manipulation"
subtitle: "我在第一份工作中负责的 VLA 与模仿学习策略真机部署、长序列操作验证及推理-执行链路问题定位实践。"
description: "我在第一份工作中做 VLA 策略推理、真机验证和问题定位，这里保留了当时的机械臂操作录像。"
summaryEn: "Real-robot engineering experience deploying Vision-Language-Action (VLA) and imitation learning policies, evaluating closed-loop manipulation, and diagnosing inference-to-execution failure modes."
heroImage: "/assets/img/projects/vla/cover.webp"
featureVideo:
  src: "/assets/videos/vla/loop.mp4"
  poster: "/assets/img/projects/vla/loop.webp"
  caption: "第一份工作期间保存的 VLA 真机操作演示片段。"
order: 9
category: "embodied-execution"
outcomes:
  - "real-robot"
  - "engineering-application"
evidence: "work-recording"
featured: false
role: "第一份工作 · VLA 策略部署与真机验证"
status: "工程应用 · 真机演示录像"
math: false
mermaid: true
metrics:
  - "VLA 策略真机闭环验证"
  - "4 段真机操作演示录像"
  - "推理-执行链路故障定位"
metricsEn:
  - "Real-Robot VLA Deployment"
  - "4 Hardware Demo Recordings"
  - "Inference-Execution Diagnostics"
keywordsEn:
  - "VLA Policies"
  - "Imitation Learning"
  - "Real-Robot Eval"
  - "PyTorch / ROS"
stack:
  - "Python"
  - "PyTorch"
  - "ROS"
  - "VLA"
  - "模仿学习"
highlights:
  - value: "真机闭环"
    label: "完成视觉-语言-动作策略在实体机械臂上的推理部署与任务验证"
  - value: "4 段实录"
    label: "保留桌面抓取、精细放置与连续操作等多组真实机械臂演示"
  - value: "问题定位"
    label: "聚焦观测延迟、动作分块跳变、分布外退化等真机落地瓶颈"
buttons:
  - label: "相关笔记：Pi 系列 VLA 原理"
    url: "/posts/Pi系列VLA原理解析/"
    icon: "lucide:book-open"
    primary: true
  - label: "相关笔记：ACT 与 Diffusion Policy"
    url: "/posts/ACT与DiffusionPolicy原理解析/"
    icon: "lucide:book-open"
  - label: "延伸仿真：VLA 桥接执行护栏"
    url: "/projects/vla-control-bridge/"
    icon: "lucide:shield-check"
tags:
  - "VLA"
  - "模仿学习"
  - "具身智能"
---

## 1. 概述（Overview）

本条目记录我在第一份工作期间围绕**视觉-语言-动作（VLA）与模仿学习策略**开展的真机部署、闭环验证与问题定位工程实践。核心工作在于把离线训练好的多模态策略模型稳定接入实体机械臂控制器，并在真实物理约束与环境扰动下定位任务失败的根因。

---

## 2. 研究动机（Motivation）

端到端 VLA / 模仿学习模型在离线验证集上的动作预测误差（如 MSE / L1）并不能直接等价于真机闭环成功率。实体部署时面临相机帧率与推理延迟、低频动作块（Action Chunk）向高频伺服环下发时的跳变冲击、工作空间边界安全以及物体位姿偏移下的复现退化等问题，必须依赖系统的真机评测与可观测诊断手段。

---

## 3. 主要贡献与范围（Contributions）

- **工程部署与真机验证（Engineering Application & Validation）**：基于 PyTorch 与 ROS 搭建真机推理-执行链路，完成多组桌面抓取与物体操作任务的实机闭环测试。
- **失败模式归纳与后续衍生（Diagnostics & Follow-up）**：在实践中识别出策略直通执行层导致的块间跳变、断流抖动与越界风险，相关经验直接促成了后续站内开源的 [VLA 到低层控制的桥接执行层](/projects/vla-control-bridge/) 故障注入评测工作与 [Progress Probes P²](/research/deepdive/progress-probes-vla-runtime-monitoring/) 运行时监控精读。

---

## 4. 方法与原理（Methodology）

真机 VLA 闭环包含三个核心环节：

1. **多视角观测与状态对齐**：同步腕部/第三方 RGB 图像、本体关节位置/夹爪状态与自然语言任务指令，处理图像预处理与时间对齐；
2. **动作块推理（Action Chunking）**：策略模型以低频（典型 5–20 Hz）输出未来 $H$ 步关节空间或末端空间增量/绝对动作序列；
3. **底层跟踪执行与异常处理**：通过桥接插值层将离散动作块转化为连续控制指令下发给机械臂伺服控制器，同时监控关节限位、过载与执行停滞。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  O["真机多模态观测<br/>RGB 图像 + 本体状态 + 任务文本"] --> M["VLA / 模仿学习推理服务<br/>(PyTorch · 低频输出 Action Chunk)"]
  M -->|"动作序列"| B["ROS 控制桥接与插值<br/>时间对齐 + 速度/限位检查"]
  B -->|"高频位置/速度/阻抗指令"| R["实体机械臂与夹爪闭环执行"]
  R -->|"状态反馈与视频日志"| O
```

---

## 6. 演示与可视化（Demonstration）

以下保留了第一份工作期间真实采集的四段实体机械臂 VLA 操作演示录像：

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-1.webp" title="VLA 真机演示 1">
      <source src="/assets/videos/vla/vla-demo-1.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">真机演示录像 1。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-2.webp" title="VLA 真机演示 2">
      <source src="/assets/videos/vla/vla-demo-2.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">真机演示录像 2。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-3.webp" title="VLA 真机演示 3">
      <source src="/assets/videos/vla/vla-demo-3.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">真机演示录像 3。</figcaption>
</figure>

<figure class="video-embed my-6">
  <div class="video-embed__frame">
    <video controls playsinline preload="metadata" poster="/assets/img/projects/vla/vla-demo-4.webp" title="VLA 真机演示 4">
      <source src="/assets/videos/vla/vla-demo-4.mp4" type="video/mp4" />
    </video>
  </div>
  <figcaption class="text-base-content/55 mt-2 text-center text-xs italic">真机演示录像 4。</figcaption>
</figure>

---

## 7. 实验结果（Experimental Results）

- **真机演示验证**：四段真机录像展示了实体机械臂在真实桌面场景下依据视觉-语言策略执行连续操作的能力。
- **严谨性说明**：由于相关模型权重、数据规模与内部评测报告属于过往雇主企业保密范畴，本页不附带或编造具体任务成功率百分比、训练 Epoch 或推理延时统计；关于底层动作块执行安全性与容错机制的定量仿真消融，已独立开源实现于 [VLA 桥接执行层](/projects/vla-control-bridge/)。

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **异步推理延迟与时间错位**：大模型前向推理耗时波动会导致旧动作块尚未执行完或已过期才收到新块；若不做时间戳对齐与速度/加速度连续过渡，会在块切换边界诱发可见机械抖动。
- **复合误差与失败归因困难**：当抓偏或接触滑移发生时，真机系统若缺乏策略内部进展探针（Progress Probe）和独立执行层护栏，很难区分究竟是视觉泛化失效、动力学跟踪落后还是夹爪接触打滑。
- **安全边界与策略自主性的矛盾**：绝对硬裁剪会保护机械臂不撞桌面，但也可能阻止模型执行靠近边界的合法恢复动作；因此执行层只能承担确定性包络兜底，语义级重规划仍须回到策略层。

---

## 9. 局限性与边界（Limitations）

- **企业数据与代码不可公开**：录像仅为公开展示片段，不包含企业内部训练数据集规模、微调超参数、硬件平台细节或跨任务统计成功率。
- **纯端到端执行缺乏可解释安全界**：未接入显式运动学/动力学层与在线任务进展检测时，端到端策略在长序列多阶段接触任务中的可预测性仍受限于训练分布覆盖度。

---

## 10. 复现说明（Reproduction）

- **非公开源码声明**：本工作项目的模型权重、采集数据与部署代码属企业内部资产，无法对外开源。
- **公开工程延伸与原理解析**：如果关注“如何让 VLA 策略安全接入 500 Hz 伺服控制环”，可直接运行站内完全开源的 [VLA 桥接执行层](/projects/vla-control-bridge/) 故障注入实验；关于 VLA 与模仿学习模型架构的系统原理，请阅读第 11 节关联文章。

---

## 11. 参考文献与延伸阅读（References）

- K. Black et al. *$\pi_0$: A Vision-Language-Action Flow Model for General Robot Control*. Physical Intelligence, 2024.
- T. Z. Zhao et al. *Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware (ACT)*. RSS 2023.
- C. Chi et al. *Diffusion Policy: Visuomotor Policy Learning via Action Diffusion*. RSS 2023.
- 站内配套笔记与延伸项目：[Pi 系列 VLA 原理解析](/posts/Pi系列VLA原理解析/) · [ACT 与 Diffusion Policy 原理解析](/posts/ACT与DiffusionPolicy原理解析/) · [具身智能数据获取的演进](/posts/具身智能数据获取的演进/) · [VLA 桥接执行层](/projects/vla-control-bridge/)
