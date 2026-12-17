---
title: "接触与力控失败案例的确定性复现"
titleEn: "Deterministic Contact & Force-Control Failure Replay"
subtitle: "同一套变刚度与延时力控律下做严格消融：不加能量罐触发约 42 mm / 7.3 Hz 极限环弹跳，加入障碍函数能量罐后阀门限流并稳态收敛。"
description: "MuJoCo 1 kHz 接触力控严格消融实验：同一组控制增益、刚度跳变、2° 未知法向偏角与 12 ms 测力延迟下，对比无能量罐基线大幅离地弹跳（约 42 mm / 7.3 Hz）与障碍函数能量罐阀门稳态收敛效果。"
summaryEn: "1 kHz MuJoCo strict ablation under identical gains, 180→1750 N/m stiffness jump, 2° unmodeled tilt, and 12 ms force delay: baseline bounces ~42.2 mm at 7.3 Hz (84.96 N RMSE), while barrier energy-tank gating stabilizes at 0.599 N RMSE (-99.3%)."
heroImage: "/assets/img/projects/contact-failure-replay/poster.webp"
featureVideo:
  src: "/assets/videos/contact-failure-replay/contact-comparison.mp4"
  poster: "/assets/img/projects/contact-failure-replay/poster.webp"
  aspectRatio: "16 / 9"
  caption: "MuJoCo 1 kHz 严格消融 · 同一控制律仅差能量罐阀门 γ(T) · 2° 未知偏角 + 12 ms 测力延迟"
order: 8
category: "bimanual-compliant"
outcomes:
  - "simulation"
  - "open-source"
  - "algorithm-reproduction"
evidence: "simulation"
featured: false
role: "场景与判据设计 / 消融验证 / 仿真脚本实现"
period: "2026.10 起"
status: "公开消融实验 · 视频与逐样本日志已发布"
math: true
mermaid: true
metrics:
  - "同控制律消融：稳态 RMSE 84.96 → 0.60 N"
  - "阀门 γ 实测最低 0.00019 · 5983 步限流"
  - "基线 2.212 s 失稳 · 约 42 mm 离地弹跳"
metricsEn:
  - "Steady RMSE: 84.96 → 0.599 N (-99.3%)"
  - "55 → 2 Contact Losses (100% Duty)"
  - "Valve γ → 0.00019 (5983 Steps)"
keywordsEn:
  - "Contact Bounce"
  - "12 ms Force Delay"
  - "Energy Tank Valve"
  - "Strict Ablation"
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

## 1. 概述（Overview）

本项目将机器人接触力控中最棘手的工程失稳现象——**在线刚度跳变 + 接触面法向估计误差 + 测力延迟诱发的极限环弹跳（Contact Chatter）**——写成固定种子的确定性 MuJoCo 1 kHz 仿真复现模块与严格单变量消融实验，用于定量检验障碍函数能量罐阀门 $\gamma(T)$ 在同控制律、同增益条件下截断非无源能量注入的真实效果。

---

## 2. 研究动机（Motivation）

在真实机械臂力控调试中，接触弹跳往往偶发且难以归因：一旦在对比组中同时调小力反馈增益或切换了不同的阻尼结构，就无法分辨稳定性到底来自“算法本身”，还是单纯因为降低了控制带宽。因此需要构造**除 $\gamma(T)$ 阀门开关外其余代码与参数完全逐字节一致**的严格消融对照，并配备机器可求值的失稳判据。

---

## 3. 主要贡献与范围（Contributions）

- **失稳工况复现与判据工程（Engineering & Failure Replay）**：构建含 `2.0°` 未建模表面倾角、`12.0 ms` 测力延迟、固定种子噪声（`#20261031`, $\sigma=0.12\text{ N}$）及 $t=2.0\text{ s}$ 刚度跳变的 1 kHz MuJoCo 接触基准，并定义四项可执行断言（`FORCE_OVERSHOOT`、`CONTACT_CHATTER`、`ENERGY_GROWTH`、`STEADY_RMSE_EXCEEDED`）。
- **无源阀门严格消融验证（Algorithm Reproduction & Validation）**：在完全相同的控制律与积分器实现下，对照开启/关闭障碍函数能量罐阀门 $\gamma(T)$ 的能量流、接触占空比与稳态力跟踪精度。

---

## 4. 方法与原理（Methodology）

两段 8.0 s 运行使用完全相同的 MuJoCo 6 轴力矩机械臂（1 kHz 物理步长与 1 kHz 力矩控制），期望法向力 $F_d = 15.0\text{ N}$。在 $t = 2.0\text{ s}$ 时执行在线刚度跳变（$K_z: 180 \to 1750\text{ N/m}$）与延时力反馈增益斜坡（$K_p = 2.20, K_i = 12.0, D_z = 28.0\text{ N}\cdot\text{s/m}$）。法向控制律拆分为无源基础项与受阀门调控的主动端口项：

$$
f_z = \underbrace{\big(-F_d + K_{\mathrm{soft}}(z_0 - z) - D_z\dot z\big)}_{\text{恒定力前馈 + 软弹簧 + 阻尼}} \;+\; \gamma(T)\,\underbrace{\Big(\Delta K_z(t)(p_{\mathrm{ref},z} - 0.002 - z) - \frac{\Delta K_z(t)}{K_{\mathrm{high}} - K_{\mathrm{soft}}}\big(K_p e_f + K_i I_f\big)\Big)}_{\text{变刚度增量与延时力反馈端口 } f_{\mathrm{act}}}.
$$

其中 $I_f = \mathrm{clip}\!\left(\int \gamma(T)\,e_f\,dt,\,-2,\,2\right)$ 为阀门门控积分器（防止阀门关闭期间积分饱和飞车），主动端口仅在 $F_d > 0$ 时启用：
- **基线（`use_energy_tank = False`）**：$\gamma \equiv 1$，变刚度增量与 12 ms 延时力环持续向接触面泵入正功；
- **消融组（`use_energy_tank = True`）**：虚拟罐储能 $T(x_t)=\tfrac{1}{2}x_t^2 \in [0.015, 0.120]\text{ J}$（初始 $0.0157\text{ J}$），受上界障碍因子 $\beta(T)=\max(0, 1-(T/T_{\max})^4)$ 限制从垂直阻尼耗散 $P_{\mathrm{diss},z}=D_z\dot z^2$ 按 $0.8\%$ 比例充能，并仅按正向注入功率 $\max(0, P_{\mathrm{port}})$ 扣减储能；当 $T$ 逼近下限带 $[0.0150, 0.0157]\text{ J}$ 时，阀门 $\gamma(T)$ 快速收紧并平缓回升，避免 1 kHz 符号翻转抖振。

---

## 5. 系统架构（System Architecture）

```mermaid
flowchart LR
  S["完全一致的场景与参数<br/>2.0° 倾角 + 12 ms 延迟 + t=2.0 s 刚度跳变 180→1750 N/m"] --> C["同一变刚度与力反馈控制律"]
  C -->|"基线：无能量罐 γ ≡ 1"| B["主动端口功率直接注入 → 约 42 mm / 7.3 Hz 极限环弹跳"]
  C -->|"消融组：障碍函数能量罐 γ(T) ∈ [0, 1]"| T["T ∈ [0.015, 0.12] J，耗尽至下限自动关小阀门 γ"]
  B --> E["1 kHz MuJoCo 闭环与可执行断言判据"]
  T --> E
```

---

## 6. 演示与可视化（Demonstration）

页面顶部视频展示了双视角并排同步对比：在 $t = 2.0\text{ s}$ 之前两组完全重合；$t = 2.0\text{ s}$ 刚度跳变后，基线因延时相位滞后与正功注入迅速进入约 `42.2 mm` 峰值离地、`7.3 Hz` 周期宏观弹跳，而消融组阀门收紧后保持连续接触并稳态贴合桌面扫描。

---

## 7. 实验结果（Experimental Results）

全部数据由公开脚本在 8000 个 1 kHz 物理步中实测统计（CSV 按 200 Hz 记录；脚本不预设结果结论，直接输出判据状态）：

| 判据 / 指标项 | 验收判据阈值 | 基线（同控制律 · $\gamma \equiv 1$） | 消融组（同控制律 · 能量罐阀门 $\gamma(T)$） |
| --- | --- | --- | --- |
| **综合稳定性判定** | 全部断言通过为 `STABLE` | **`UNSTABLE`**（`2.212 s` 首次触发；四项判据最终均触发） | **`STABLE`**（0 项违例） |
| 接触冲击峰值力 $F_{\max}$ | $\le 50.0\text{ N}$ | **441.77 N**（触发 `FORCE_OVERSHOOT`） | **34.94 N** |
| 接触建立后脱离次数 | $\le 4$ 次（$t \ge 1.5\text{ s}$） | **55 次**（稳态占空比 10.2%，约 42.2 mm / 7.3 Hz 离地弹跳，触发 `CONTACT_CHATTER`） | **2 次**（稳态占空比 **100.0%**） |
| 主动端口累计净注入功 | $\le 0.40\text{ J}$ | **+182.89 J**（触发 `ENERGY_GROWTH`） | **−0.0024 J**（峰值 `+0.00012 J`） |
| 稳态法向力 RMSE（$t \ge 2.8\text{ s}$） | $\le 3.0\text{ N}$ | **84.96 N**（触发 `STEADY_RMSE_EXCEEDED`） | **0.599 N**（下降 **99.3%**） |
| 接触建立后收敛时间（进入 $15 \pm 1.2\text{ N}$ 保持） | — | 未收敛 | **2.62 s**（绝对时刻约 3.47 s） |
| 能量罐储能与阀门动作 | — | 无（$\gamma \equiv 1$） | $T \in [0.01500, 0.01570]\text{ J}$；$\gamma_{\min} = \mathbf{0.00019}$，限流 **5983 步**（74.8%） |

完整指标与判据定义见 [metrics.json](/assets/data/contact-failure-replay/metrics.json)，200 Hz 对齐轨迹与能量日志见 [trajectory.csv](/assets/data/contact-failure-replay/trajectory.csv)。

---

## 8. 工程挑战与技术取舍（Engineering Challenges）

- **通信延迟与接触状态切换的震荡机理**：`12 ms` 测力延迟相当于在高频接触刚度下引入显著相位滞后，积分项在空程阶段累积（积分饱和），撞击瞬间释放过冲并把探头弹离桌面，形成自维持极限环。
- **阀门门控积分防饱和（Gated Anti-Windup）**：若只乘以 $\gamma(T)$ 而不把 $\gamma(T)$ 送入积分状态 $\int \gamma(T) e_f dt$，在阀门关闭期间积分器仍会继续累加，导致储能恢复瞬间爆冲。
- **能量罐防抖振迟滞设计**：在 $1\text{ kHz}$ 离散步进下，若阀门随 $T$ 围绕 $T_{\min}$ 线性硬截断，会产生开关高频抖振；通过设置窄过渡带 $[0.0150, 0.0157]\text{ J}$ 并在阀门收紧后平滑恢复，消除了 1 kHz 振铃（实测 5983 步平稳限流，稳态均值收敛到 `15.14 N`）。

---

## 9. 局限性与边界（Limitations）

- **刚体与正则化软接触假设**：MuJoCo 连杆按刚体建模，接触采用 `solref = [0.014, 0.95]` 正则化软接触，未包含真实谐波减速器扭转柔性、齿侧背隙与六维力传感器高频谐振。
- **参数匹配边界**：本消融展示的是特定刚度跳变（`180 → 1750 N/m`）与能量预算（$T_0 - T_{\min} = 0.0007\text{ J}$）下的机制对照；更换不同环境刚度与扰动幅值时仍需重新整定充能比例与基础软阻尼。
- **与实机/私有工程区分**：本页全部数据由公开脚本生成；早先私有仓库 `upper-body-sim-demos`（入口 `armlab-contact`）属于另一套独立多场景测试集，数字不混用。

---

## 10. 复现说明（Reproduction）

```bash
pip install -r scripts/requirements.txt
python3 scripts/generate_contact_failure_showcase.py
npm run build
```

仅复算指标与 CSV 可加 `--simulate-only --output-root /tmp/contact-check`，源码见 [generate_contact_failure_showcase.py](https://github.com/JiangShangJiu/jiangshangjiu.github.io/blob/main/scripts/generate_contact_failure_showcase.py)。

---

## 11. 参考文献与延伸阅读（References）

- N. Hogan. *Impedance Control: An Approach to Manipulation*. ASME J. Dyn. Syst., Meas., Control, 1985.
- F. Ferraguti, C. Secchi, C. Fantuzzi. *A tank-based approach to impedance control with variable stiffness*. IEEE ICRA, 2013.
- 站内配套推导与真机项目：[阻抗控制与力控](/posts/阻抗控制与力控/) · [阻抗 / 导纳 / 柔顺与 MIT 控制的区别](/posts/阻抗-导纳-柔顺与MIT控制的区别/) · [基于能量罐的机械臂柔顺控制](/projects/energy-tank-compliant-control/)
