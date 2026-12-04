---
title: "接触与力控失败案例的确定性复现"
subtitle: "同一套变刚度与延时力控律下做严格消融：不加能量罐触发极限环弹跳，加入障碍函数能量罐后阀门限流并稳态收敛。"
description: "MuJoCo 1 kHz 接触力控严格消融实验：同一组控制增益、刚度跳变、2° 未知法向偏角与 12 ms 测力延迟下，对比无能量罐基线大幅离地弹跳（约 42 mm / 7.3 Hz）与障碍函数能量罐阀门稳态收敛效果。"
heroImage: "/assets/img/projects/contact-failure-replay/poster.webp"
featureVideo:
  src: "/assets/videos/contact-failure-replay/contact-comparison.mp4"
  poster: "/assets/img/projects/contact-failure-replay/poster.webp"
  aspectRatio: "16 / 9"
  caption: "MuJoCo 1 kHz 严格消融 · 同一控制律仅差能量罐阀门 γ(T) · 2° 未知偏角 + 12 ms 测力延迟"
order: 7
evidence: "simulation"
role: "场景与判据设计 / 消融验证 / 仿真脚本实现"
period: "2026.10 起"
status: "公开消融实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "同控制律消融：稳态 RMSE 84.96 → 0.60 N"
  - "阀门 γ 实测最低 0.00019 · 5983 步限流"
  - "基线 2.212 s 失稳 · 约 42 mm 离地弹跳"
stack:
  - "Python"
  - "MuJoCo"
  - "变刚度力控"
  - "能量罐无源控制"
highlights:
  - value: "−99.3%"
    label: "同控制律稳态力 RMSE：基线 84.96 N → 能量罐 0.599 N"
  - value: "55 → 2"
    label: "接触建立后脱离次数（稳态占空比 10.2% → 100.0%，基线离地弹跳峰值约 42.2 mm / 7.3 Hz）"
  - value: "γ → 0.00019"
    label: "能量罐阀门实测主动限流 5983 步，端口净注入功 +182.89 J → −0.0024 J"
  - value: "2.212 s"
    label: "基线首次触发可执行失稳判据时刻（四项判据最终均触发，稳态 RMSE 按 t ≥ 2.8 s 窗口判定）"
buttons:
  - label: "复现指标与判据"
    url: "/assets/data/contact-failure-replay/metrics.json"
    icon: "lucide:chart-no-axes-combined"
    primary: true
  - label: "逐样本轨迹 CSV"
    url: "/assets/data/contact-failure-replay/trajectory.csv"
    icon: "lucide:file-spreadsheet"
  - label: "复现脚本源码"
    url: "https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_contact_failure_showcase.py"
    icon: "simple-icons:github"
    external: true
  - label: "笔记：阻抗控制与力控"
    url: "/posts/阻抗控制与力控/"
    icon: "lucide:book-open"
  - label: "笔记：阻抗 / 导纳 / 柔顺对比"
    url: "/posts/阻抗-导纳-柔顺与MIT控制的区别/"
    icon: "lucide:book-open"
tags:
  - "仿真"
  - "力控"
  - "柔顺控制"
  - "能量罐"
  - "失败复现"
---

## 要解决的问题

力控与柔顺控制的失败——刚度在线跳变注入能量、接触面法向估计误差、延时力环诱发的极限环弹跳——在实验中往往**偶发、难归因、难以做公平对照**。如果对照组同时改了好几项增益或控制结构，就无法分辨稳定性究竟来自哪一个机制。

本模块把失稳机制写成**固定种子的确定性场景 + 可求值的断言判据 + 严格消融开关**，在完全相同的机器人模型、增益、刚度跳变和传感器扰动下，单独检验障碍函数能量罐是否真正限制了非无源功率注入。

## 实验设计与消融控制律

两段 8.0 s 运行使用完全相同的 MuJoCo 6 轴力矩机械臂（1 kHz 物理步长与 1 kHz 力矩控制），以及完全一致的扰动配置：期望法向力 $F_d = 15.0\text{ N}$、控制器未知的 $2.0^\circ$ 工件表面倾角、$12.0\text{ ms}$ 测力延迟，以及固定种子（`#20261031`）的高斯测量噪声（$\sigma = 0.12\text{ N}$）。

在 $t = 2.0\text{ s}$ 时，两组控制器执行完全一致的在线刚度跳变（$K_z: 180 \to 1750\text{ N/m}$）与延时力反馈增益斜坡（$K_p = 2.20, K_i = 12.0, D_z = 28.0\text{ N}\cdot\text{s/m}$）。法向控制律拆分为无源基础项与非无源主动端口项：

$$
f_z = \underbrace{\big(-F_d + K_{\mathrm{soft}}(z_0 - z) - D_z\dot z\big)}_{\text{恒定力前馈 + 软弹簧 + 阻尼}} \;+\; \gamma(T)\,\underbrace{\Big(\Delta K_z(t)(p_{\mathrm{ref},z} - 0.002 - z) - \frac{\Delta K_z(t)}{K_{\mathrm{high}} - K_{\mathrm{soft}}}\big(K_p e_f + K_i I_f\big)\Big)}_{\text{变刚度增量与延时力反馈端口 } f_{\mathrm{act}}}.
$$

其中 $I_f = \mathrm{clip}\!\left(\int \gamma(T)\,e_f\,dt,\,-2,\,2\right)$ 是阀门门控的积分状态，$p_{\mathrm{ref},z} - 0.002$ 表示法向参考位置带 2 mm 偏置；主动端口仅在 $F_d > 0$ 时启用。两组运行共享上述全部实现，唯一差异是 $\gamma$ 的开关。

```mermaid
flowchart LR
  S["完全一致的场景与参数<br/>2.0° 倾角 + 12 ms 延迟 + t=2.0 s 刚度跳变 180→1750 N/m"] --> C["同一变刚度与力反馈控制律"]
  C -->|"基线：无能量罐 γ ≡ 1"| B["主动端口功率直接注入 → 极限环弹跳"]
  C -->|"消融组：障碍函数能量罐 γ(T) ∈ [0, 1]"| T["T ∈ [0.015, 0.12] J，耗尽至下限自动关小阀门 γ"]
  B --> E["1 kHz MuJoCo 闭环与可执行断言判据"]
  T --> E
```

两组运行的**唯一代码差异**是 $\gamma$ 的开关：
- **基线（`use_energy_tank = False`）**：$\gamma \equiv 1$，变刚度增量与延时力反馈项产生的正功直接注入接触环；
- **消融组（`use_energy_tank = True`）**：虚拟罐储能 $T(x_t)=\tfrac{1}{2}x_t^2 \in [0.015, 0.120]\text{ J}$（初始 $0.0157\text{ J}$），受上界障碍因子 $\beta(T)=\max(0, 1-(T/T_{\max})^4)$ 限制从垂直阻尼耗散 $P_{\mathrm{diss},z}=D_z\dot z^2$ 按 $0.8\%$ 比例充能，并仅按正向注入功率 $\max(0, P_{\mathrm{port}})$ 扣减储能；当 $T$ 回落至下限带 $[0.0150, 0.0157]\text{ J}$ 时，阀门 $\gamma(T)$ 快速收紧、平缓回升，避免 1 kHz 符号翻转抖振。

## 指标与可执行判据对照

以下结果全部由公开脚本实测统计（共 8000 个 1 kHz 物理步，CSV 按 200 Hz 记录；脚本不预设结果断言，直接输出判据结果）：

| 判据 / 指标项 | 验收判据阈值 | 基线（同控制律 · $\gamma \equiv 1$） | 消融组（同控制律 · 能量罐阀门 $\gamma(T)$） |
| --- | --- | --- | --- |
| **综合稳定性判定** | 全部断言通过为 `STABLE` | **`UNSTABLE`**（`2.212 s` 首次触发；四项判据最终均触发） | **`STABLE`**（0 项违例） |
| 接触冲击峰值力 $F_{\max}$ | $\le 50.0\text{ N}$ | **441.77 N**（触发 `FORCE_OVERSHOOT`） | **34.94 N** |
| 接触建立后脱离次数 | $\le 4$ 次（$t \ge 1.5\text{ s}$） | **55 次**（稳态占空比 10.2%，约 42.2 mm / 7.3 Hz 离地弹跳，触发 `CONTACT_CHATTER`） | **2 次**（稳态占空比 **100.0%**） |
| 主动端口累计净注入功 | $\le 0.40\text{ J}$ | **+182.89 J**（触发 `ENERGY_GROWTH`） | **−0.0024 J**（峰值 `+0.00012 J`） |
| 稳态法向力 RMSE（$t \ge 2.8\text{ s}$） | $\le 3.0\text{ N}$ | **84.96 N**（触发 `STEADY_RMSE_EXCEEDED`） | **0.599 N**（下降 **99.3%**） |
| 接触建立后收敛时间（进入 $15 \pm 1.2\text{ N}$ 保持） | — | 未收敛 | **2.62 s**（绝对时刻约 3.47 s） |
| 能量罐储能与阀门动作 | — | 无（$\gamma \equiv 1$） | $T \in [0.01500, 0.01570]\text{ J}$；$\gamma_{\min} = \mathbf{0.00019}$，限流 **5983 步**（74.8%） |

在 $t = 2.0\text{ s}$ 之前，两组处于完全相同的软接触低刚度阶段（$\gamma = 1.0$），力跟踪行为完全一致；$t = 2.0\text{ s}$ 刚度跳变后，基线在 12 ms 延时力反馈下持续向接触环泵入能量（累计 $+182.89\text{ J}$），探头出现约 42.2 mm 峰值离地、7.3 Hz 周期的宏观弹跳与 441.77 N 撞击尖峰；而消融组在能量耗尽至 $T_{\min}$ 附近时通过阀门 $\gamma$ 把非无源端口压到接近零（$\gamma_{\min}=0.00019$），依赖底层的保守软弹簧与阻尼在接触建立后 $2.62\text{ s}$（绝对时刻约 $3.47\text{ s}$）平稳收敛到 $15.14\text{ N}$。

完整参数配置与消融统计见 [metrics.json](/assets/data/contact-failure-replay/metrics.json)，200 Hz 对齐轨迹与关节日志见 [trajectory.csv](/assets/data/contact-failure-replay/trajectory.csv)。

## 仿真范围与边界

- **刚体与软接触近似**：MuJoCo 连杆按刚体建模，接触采用 `solref = [0.014, 0.95]` 的正则化软接触，未包含谐波减速器扭转柔性与齿侧背隙；
- **能量罐边界**：能量罐按单方向保守耗散充能设定，参数（如初始预算 $T_0 - T_{\min} = 0.0007\text{ J}$）与特定刚度跳变场景匹配，代表在既有控制架构中验证无源阀控机制的有效性，不代表所有外部扰动下无需再整定；
- **公开复现与私有工程区分**：本页全部数据与视频由公开脚本 [generate_contact_failure_showcase.py](https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_contact_failure_showcase.py) 生成；早先私有仓库 `upper-body-sim-demos`（入口 `armlab-contact`）属于另一套独立多场景测试集，其内部报告数字与本页无对应关系。

关于阻抗、导纳与能量罐无源性的完整推导见[阻抗控制与力控](/posts/阻抗控制与力控/)，Franka Panda 实机三类能量罐控制器实验见[基于能量罐的机械臂柔顺控制](/projects/energy-tank-compliant-control/)。

## 复现

在本站工程根目录直接运行即可复算逐样本消融指标并渲染对比视频：

```bash
pip install -r scripts/requirements.txt
python3 scripts/generate_contact_failure_showcase.py
npm run build
```

若仅需复算指标与 CSV，可加 `--simulate-only --output-root /tmp/contact-check`。
