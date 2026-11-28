---
title: "接触与力控失败案例的确定性复现"
subtitle: "把力控失稳从『偶发现象』变成可执行的实验资产：场景、判据、日志、固定种子逐样本回放，缺一不可。"
description: "MuJoCo 1 kHz 接触力控失败复现台：将刚性表面冲击、3.5° 法向偏角与 6 ms 测力延迟写成确定性配置与断言判据，对照基线弹跳失稳与障碍函数能量罐无源调制。"
heroImage: "/assets/img/projects/contact-failure-replay/poster.webp"
featureVideo:
  src: "/assets/videos/contact-failure-replay/contact-comparison.mp4"
  poster: "/assets/img/projects/contact-failure-replay/poster.webp"
  aspectRatio: "16 / 9"
  caption: "MuJoCo 1 kHz 力控接触闭环 · 3.5° 未知法向偏角 + 6 ms 测力延迟 · 固定种子 #20261031"
order: 7
role: "独立完成（失稳场景建模 / 无源护栏控制器 / 断言判据与回放脚本）"
period: "2026.10 起"
status: "确定性复现实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "基线稳态 RMSE 63.6 N · UNSTABLE"
  - "能量罐 RMSE 0.11 N · 0.49 s 收敛"
  - "固定种子逐位一致回放验证"
stack:
  - "Python"
  - "MuJoCo"
  - "阻抗 / 力位混合控制"
  - "能量罐无源控制"
highlights:
  - value: "−99.8%"
    label: "稳态力跟踪 RMSE：基线 63.64 N → 能量罐 0.112 N"
  - value: "0.49 s"
    label: "能量罐侧进入 15 ± 1.2 N 稳定带且零接触脱离"
  - value: "328.6 N"
    label: "基线冲击峰值（58 次弹跳脱离，0.958 s 触发失稳判据）"
  - value: "Bitwise"
    label: "重跑基线力序列逐位全等，判据触发时刻精确一致"
buttons:
  - label: "复现指标与判据"
    url: "/assets/data/contact-failure-replay/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "逐样本轨迹 CSV"
    url: "/assets/data/contact-failure-replay/trajectory.csv"
    icon: "lucide:file-spreadsheet"
  - label: "笔记：阻抗控制与力控"
    url: "/posts/阻抗控制与力控/"
    icon: "lucide:book-open"
  - label: "笔记：阻抗 / 导纳 / 柔顺对比"
    url: "/posts/阻抗-导纳-柔顺与MIT控制的区别/"
    icon: "lucide:book-open"
  - label: "原始多模块仓库（需权限）"
    url: "https://cursor.com/codebase/zhang-gemeng/upper-body-sim-demos"
    icon: "lucide:code"
    external: true
tags:
  - "仿真"
  - "力控"
  - "柔顺控制"
  - "能量罐"
  - "失败复现"
---

## 要解决的问题

力控与柔顺控制的失败——接触瞬间的力冲击、刚度失配引发的极限环弹跳、接触面法向估计误差导致的耦合顶撞、延时力环诱发的接触抖振——在实验中往往**偶发、难归因、无法复现**。一次失稳过去之后，剩下的通常只有一段录像和几句口头描述，既不能回放，也不能挂进回归测试。

这个模块把「失稳本身」当作实验对象：每一类失稳机制写成**显式声明的参数化场景**（接触刚度/阻尼、几何法向偏角、测力链路延迟与噪声种子），配一组**可求值的断言判据**（冲击超调、接触脱离计数、非无源注入功、稳态误差），固定随机种子即可逐样本确定性复现。

## 实验架构与无源调制机制

本页公开的对照场景使用同一台六轴力矩驱动机械臂，在 **1 kHz** MuJoCo 物理与控制频率下接近刚性工件表面，随后一边沿切向二维轨迹扫描，一边维持 $F_d = 15.0\text{ N}$ 的期望法向接触力。场景显式注入三项常见失配：**工件表面存在控制器未知的 $3.5^\circ$ 倾角**、**测力反馈存在 $6\text{ ms}$ 管线延迟**、以及固定种子（`#20261031`）的高斯测力噪声（$\sigma = 0.12\text{ N}$）。

```mermaid
flowchart LR
  S["参数化失稳场景<br/>3.5° 法向偏角 + 6 ms 测力延迟 + 种子 #20261031"] --> B["基线：接触刚度跳变 + 代数比例延时力反馈"]
  S --> G["改进：低通柔顺力调节 + 障碍函数能量罐端口调制"]
  B -->|"相位滞后 + 斜面高度顶撞"| L1["1 kHz MuJoCo 接触闭环 → 全量日志"]
  G -->|"T(x_t) ∈ [0.03, 0.75] J 无源阀门"| L1
  L1 --> C["可执行断言判据求值<br/>冲击峰值 / 接触脱离次数 / 注入功 / 稳态 RMSE"]
  C --> R["二次从零回放校验<br/>断言力序列 Bitwise 全等"]
```

改进侧引入带光滑上界障碍函数的虚拟能量罐 $T(x_t)=\tfrac{1}{2}x_t^2 \in [T_{\min}, T_{\max}]$：

$$
\dot T = \beta(T)\,P_{\mathrm{diss}} - \gamma(T, P_{\mathrm{req}})\,P_{\mathrm{req}},\qquad
\beta(T)=\max\!\Big(0,\,1-\big(T/T_{\max}\big)^4\Big).
$$

其中 $P_{\mathrm{diss}}$ 为切向与法向阻尼耗散功率，所有可能向受控对象注入正功率的控制项 $P_{\mathrm{req}} = f_{\mathrm{port}}\dot z > 0$ 必须经阀门 $\gamma \in [0,1]$ 从罐中支取；同时去除高频代数力直通项，避免 $6\text{ ms}$ 延迟在接触谐振频率处穿越相位稳定裕度，并让法向力端口顺应 $3.5^\circ$ 斜面高度变化而不与标称水平高度硬顶。

## 指标与可执行判据对照

两组控制器在完全相同的模型、初始构型、轨迹与噪声种子下运行 **8.0 s**（8000 个采样步），判据阈值与实测结果如下：

| 判据 / 指标项 | 验收判据阈值 | 基线（无护栏刚度/力直驱） | 改进（障碍函数能量罐） |
| --- | --- | --- | --- |
| **综合稳定性判定** | 全部断言通过为 `STABLE` | **`UNSTABLE`**（`0.958 s` 首次触发） | **`STABLE`**（0 项违例） |
| 接触冲击峰值力 $F_{\max}$ | $\le 60.0\text{ N}$ | **328.6 N**（触发 `FORCE_OVERSHOOT`） | **23.04 N** |
| 接触建立后脱离次数 | $\le 4$ 次（$t \ge 1.5\text{ s}$） | **58 次**（占空比仅 7.1%，触发 `CONTACT_CHATTER`） | **0 次**（稳态接触占空比 **100%**） |
| 非无源端口累计注入功 | $\le 1.20\text{ J}$ | **+86.33 J**（触发 `ENERGY_GROWTH`） | **+0.009 J**（罐储能有界 $\le 0.32\text{ J}$） |
| 稳态法向力 RMSE（$t \ge 2.5\text{ s}$） | $\le 3.0\text{ N}$ | **63.64 N**（触发 `STEADY_RMSE_EXCEEDED`） | **0.112 N**（相对下降 **99.8%**） |
| 收敛时间（进入 $15 \pm 1.2\text{ N}$ 保持） | — | 未收敛（持续弹跳极限环） | **0.489 s** |

对照现象非常清晰：基线在延时比例力环与斜面标称位置刚度的共同作用下，把接触面变成了持续抽能的弹跳极限环；改进侧在消除高频延时力直通并接入能量罐端口约束后，约 **0.49 s** 平稳收敛至 $15.0\text{ N}$ 并全程贴合斜面滑动。生成脚本在每次运行时还会**从零重跑一次基线实验**，断言两次 `normal_force_n` 浮点数组逐位全等（`determinism_verified_bitwise: true`）。

完整实验参数、判据输出与脚本指纹见 [metrics.json](/assets/data/contact-failure-replay/metrics.json)，8000×2 行逐样本状态与力日志见 [trajectory.csv](/assets/data/contact-failure-replay/trajectory.csv)。

## 仿真范围与物理边界

本模块用于隔离控制律、延迟与几何失配引发的接触失稳机制，明确声明**不在当前模型覆盖范围内**的实机因素：

- **传动柔性与背隙**：机械臂连杆与关节按刚体建模，不含谐波减速器扭转柔性与齿侧背隙诱发的高阶谐振；
- **传感器真实噪声谱**：测力延迟与高斯白噪声为显式设定参数，不等同具体六维力/力矩传感器的温漂、串扰与非高斯噪声谱；
- **正则化软接触假设**：MuJoCo 采用带阻尼正则化的软接触求解（`solref` / `solimp`），与金属刚性碰撞瞬间的真实应力波传播存在系统差异。

关于阻抗、导纳与能量罐无源性的完整推导见[阻抗控制与力控](/posts/阻抗控制与力控/)，实机 Panda 上的三类能量罐控制器实验见[基于能量罐的机械臂柔顺控制](/projects/energy-tank-compliant-control/)。

## 代码与复现

直接在本站工程根目录运行即可复算逐样本数据、验证确定性断言并渲染对比视频与封面：

```bash
python3 scripts/generate_contact_failure_showcase.py
npm run build
```

若只需快速校验数值与判据而不重新编码视频，可加 `--simulate-only --output-root /tmp/contact-check`。多场景扩展工程同时维护在私有仓库（`armlab-contact`）。
