---
title: "机械臂绝对精度标定：从 2 mm 到 0.1 mm"
subtitle: "在 MuJoCo 里搭一套激光跟踪仪标定流程：MDH 误差模型、平行轴可辨识性分析、双负载关节柔顺辨识，以及独立位形上的补偿验证。"
description: "MuJoCo 6 轴机械臂绝对精度标定仿真：40 个标定位形 + 20 个独立验证位形，三靶标激光跟踪测量，22/24 可辨识方向，双负载辨识关节刚度，位置 RMS 2.14 mm → 0.098 mm。"
heroImage: "/assets/img/projects/absolute-accuracy-calibration/poster.webp"
heroImageAlt: "MuJoCo 机械臂绝对精度标定前后误差矢量对照"
featureVideo:
  src: "/assets/videos/absolute-accuracy-calibration/demo.mp4"
  poster: "/assets/img/projects/absolute-accuracy-calibration/poster.webp"
  aspectRatio: "16 / 9"
  caption: "15 s 标定前后同步对比：同一目标位姿下名义模型 vs 几何+柔顺补偿（0 / 2 / 4 kg 三负载独立验证）"
resultFigures:
  - src: "/assets/img/projects/absolute-accuracy-calibration/validation-error.webp"
    alt: "独立验证位置误差 CDF 与各负载 RMS"
    caption: "2 kg 未标定负载下的位置误差 CDF（左）与三种方法在 0/2/4 kg 下的位置 RMS（右）。"
  - src: "/assets/img/projects/absolute-accuracy-calibration/identifiability-compliance.webp"
    alt: "标定雅可比奇异值谱与关节刚度辨识"
    caption: "缩放标定雅可比的奇异值谱：22/24 个方向可辨识，2 个零空间方向来自平行轴 d 参数规范；右图为 K2–K5 的真值与双负载辨识值。"
order: 9
evidence: "simulation"
featured: false
role: "场景与算法设计 / 仿真实现"
period: "2026.11"
status: "公开仿真实验 · 视频、数据与脚本可复现"
metrics:
  - "2.14 → 0.098 mm RMS"
  - "22 / 24 可辨识方向"
  - "40 + 20 位形 · 双负载"
  - "0.1 mm 残余地板"
stack:
  - "Python"
  - "MuJoCo"
  - "NumPy / SciPy"
  - "MDH 运动学"
  - "非线性最小二乘"
  - "激光跟踪测量"
highlights:
  - value: "2.139 → 0.098 mm"
    label: "0 kg 独立验证位置 RMS：名义模型 → 几何 + 柔顺补偿（−95.4%）"
  - value: "0.103 mm"
    label: "2 kg 未参与标定负载的位置 RMS；4 kg 标定负载为 0.077 mm"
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

## 要解决的问题

工业机械臂的数据手册常写重复定位精度 ±0.02–0.05 mm，但**绝对定位精度**——第一次走到一个用坐标算出来的点能差多少——通常在 0.5–3 mm。只要工作流是“示教-再现”，这个差距无所谓；一旦要离线编程、视觉引导或多机共享世界坐标系，它就必须被标定掉。

误差来源里几何误差占大头：连杆长度、关节零位、相邻轴线的夹角与平行度。它们体现为 [DH 参数](/posts/机械臂标定/)的真实值偏离名义值。剩下的 10–20% 是非几何误差：谐波减速器扭转、齿隙、热漂移、编码器偏心。几何标定能把前一项从毫米级压到亚毫米级，但压不到零；残余的地板通常由关节柔顺、测量噪声和重复性决定。

这个项目在 MuJoCo 里复现完整链路：**建模 → 激光跟踪测量 → 参数辨识 → 补偿 → 独立位形验证**。重点不是做一段好看的动画，而是把“几何标定”和“非几何补偿”拆成可对照的两步，并在同一批测量数据上做严格消融。

```alert
type: info
title: 仿真实测，不是实机数据
description: 本页所有数字都来自固定种子的仿真脚本，不是实机测量结果。真实机械臂标定后的绝对精度通常在 0.1–0.5 mm 量级，随机器人、负载、位形集和测量设备变化；仿真里的 0.098 mm 是模型残差，不能直接当作实机可达精度。
```

## 仿真工作单元

工作单元是一台 UR5e 尺寸级别的 6 轴臂（MDH 参数、连杆质量与几何按该级别设置，但不是某个厂商的标定模型），末端刚性板上布置 3 个回光反射靶标。激光跟踪仪位于工作空间外约 2 m 处，逐点测量三个靶标；三个点构成刚体，等效获得末端 6D 位姿。

| 项目 | 设置 |
| --- | --- |
| 机器人 | 6R，Craig 修改 DH；关节 2/3/4 轴平行 |
| 真实模型 | 名义 MDH + 固定几何误差（连杆 0.1–0.8 mm、零位 0.10–0.22°、轴夹角 0.04–0.12°） |
| 测量 | 3 靶标 / 位形；跟踪仪噪声 15 µm + 6 µm/m；1% 粗大误差（0.6 mm 量级） |
| 标定 | 40 个位形 × 2 种负载（0 kg、4 kg） |
| 验证 | 20 个独立位形 × 3 种负载（0 kg、2 kg、4 kg）；**2 kg 未参与标定** |
| 关节重复性 | 每次访问附加 0.006° 的随机关节扰动，标定无法消除 |
| 位形选择 | 从 500 个候选位形中按 D-最优贪心选 40 个；验证位形与标定位形关节空间距离 > 0.35 rad |

```mermaid
flowchart LR
  A["名义 MDH 模型"] --> B["真值模型<br/>几何误差 + 关节柔顺"]
  B --> C["40 位形 × 2 负载<br/>三靶标激光跟踪"]
  C --> D["负载差分<br/>K2–K5"]
  C --> E["刚性几何标定<br/>消融基线"]
  D --> F["柔顺感知几何标定"]
  E --> G["20 个独立位形<br/>0 / 2 / 4 kg 验证"]
  F --> G
```

## 误差模型与可辨识性

第 $i$ 个关节采用 Craig 修改 DH 变换

$$
T_i = \mathrm{Tx}(a_{i-1})\,\mathrm{Rx}(\alpha_{i-1})\,\mathrm{Rz}(\theta_i)\,\mathrm{Tz}(d_i).
$$

名义参数如下（$\theta_i$ 的零位偏置为 0）：

| 关节 $i$ | $a_{i-1}$ / m | $\alpha_{i-1}$ / rad | $d_i$ / m |
| --- | ---: | ---: | ---: |
| 1 | 0 | 0 | 0.1625 |
| 2 | 0 | $\pi/2$ | 0 |
| 3 | −0.425 | 0 | 0 |
| 4 | −0.3922 | 0 | 0.1333 |
| 5 | 0 | $\pi/2$ | 0.0997 |
| 6 | 0 | $-\pi/2$ | 0.0996 |

24 个参数的误差模型在测量方程里线性化：

$$
\Delta \mathbf p = \mathbf J_\phi(\mathbf q)\,\Delta\boldsymbol\phi,
\qquad
\mathbf J_\phi = \frac{\partial \mathbf p}{\partial \boldsymbol\phi}.
$$

把 40 个位形、每个位形 3 个靶标（9 个坐标）堆叠起来，得到 $360\times 24$ 的标定雅可比。为了让不同量纲的参数可比，做缩放：长度按 1 mm、角度按 0.01°。

实际数值结果：

- **可辨识秩 22 / 24**。两个零空间方向由 $d_2,d_3,d_4$ 主导，来自关节 2/3/4 轴平行的轴向偏移规范自由度；它们不改变靶标预测位置，因此不影响补偿。
- 保留子空间的**条件数约 256**。最弱的两个方向与腕部扭转参数有关，参数本身的不确定度较大，但独立验证的预测残差仍有界——这也是为什么本页看**独立位形残差**，而不是“参数恢复得准不准”。
- 工业上常用 Hayati 的 $\beta$ 参数替换平行轴处的 $d$ 参数，以消除这类规范自由度。本项目保留 MDH 并显式报告 22/24，是为了把“哪些方向真的能被这组测量看到”讲清楚；`parameters.csv` 里的单参数估计只是一个等价解，不能逐项当作物理真值。

![标定雅可比奇异值谱与关节刚度辨识](/assets/img/projects/absolute-accuracy-calibration/identifiability-compliance.webp)

_左：缩放标定雅可比的 24 个奇异值；前 22 个为可辨识方向，后 2 个为零空间。右：K2–K5 的真值与双负载辨识值；K1/K6 在重力载荷下不可辨识。_

## 双负载关节柔顺辨识

几何模型解释不了“同一组关节角、换一个负载，TCP 会下沉”这件事。把关节看成集总扭转弹簧，关节实际角度与编码器/指令角之间差一个与重力力矩成正比的偏转：

$$
\mathbf q_{\text{true}} = \mathbf q_{\text{cmd}} + \mathrm{diag}(\boldsymbol\tau_g(\mathbf q))\,\boldsymbol\beta,
\qquad
\beta_i = \frac{1}{K_i}.
$$

直接拿绝对测量去拟合 $K$ 会和几何参数混在一起：几何标定会把一部分柔顺“吸收”进连杆参数。这里用**负载差分**把两者分开——同一组 40 个位形，分别在 0 kg 和 4 kg 下测量，两次相减，几何项完全相同，只剩载荷引起的力矩项：

$$
\Delta \mathbf p_i
=
\mathbf p_i^{(4\,\mathrm{kg})} - \mathbf p_i^{(0\,\mathrm{kg})}
=
\mathbf J(\mathbf q_i)\,\mathrm{diag}\!\left(\boldsymbol\tau_i^{\mathrm{pay}}\right)\boldsymbol\beta .
$$

对 40 个位形堆叠后是 360 个方程、6 个未知量；用非负最小二乘求解 $\beta$。结果：

| 关节 | 真值 $K$ / N·m·rad⁻¹ | 辨识值 $K$ / N·m·rad⁻¹ | 相对误差 |
| --- | ---: | ---: | ---: |
| 2 | 5.00 × 10⁴ | 5.21 × 10⁴ | +4.1% |
| 3 | 3.50 × 10⁴ | 3.09 × 10⁴ | −11.6% |
| 4 | 2.00 × 10⁴ | 1.94 × 10⁴ | −3.2% |
| 5 | 1.20 × 10⁴ | 1.21 × 10⁴ | +0.8% |
| 1 | 8.00 × 10⁴ | — | 不可辨识 |
| 6 | 8.00 × 10³ | — | 不可辨识 |

关节 1 绕竖直轴，重力不产生绕该轴的力矩；关节 6 绕工具轴，载荷布置在轴线上，重力力矩近似为零。两者在本实验里都不可辨识，按刚性处理；关节 6 的残余柔顺会计入后面约 0.1 mm 的地板。这个结论和文献里“关节 1/6 柔顺最难辨识”的经验一致。

负载差分的拟合残差是 0.104 mm（差分前 0.395 mm），可辨识的 4 个刚度方向的回归矩阵条件数约 3.4。

## 柔顺感知的几何标定与严格消融

得到 $\boldsymbol\beta$ 后，几何标定不再假设“关节角就是真实角度”，而是把柔顺项放进正向模型：

$$
\mathbf p_i
=
\mathrm{FK}\!\left(\mathbf q_i + \mathrm{diag}(\boldsymbol\tau(\mathbf q_i;m_i))\,\boldsymbol\beta;\;\boldsymbol\phi\right).
$$

然后用 0 kg 与 4 kg 的**全部 80 组测量数据**，以 Huber 损失拟合 24 个 MDH 参数。刚性基线使用完全相同的数据、相同的优化器和相同的初值，只是去掉柔顺项。两者的唯一差异是模型结构，不是数据量或自由参数个数——$\boldsymbol\beta$ 在第二步里是固定的，不参与拟合。

| 模型 | 训练残差 RMS | 说明 |
| --- | ---: | --- |
| 刚性几何标定 | 0.368 mm | 同一批 80 组数据，无柔顺项 |
| 几何 + 柔顺 | **0.075 mm** | 同一批数据，加固定的双负载刚度 |

这个对照说明：残余误差不是“几何参数没拟合够”，而是模型里缺少负载相关项。刚性模型的训练残差 0.368 mm 已经低于名义模型的 2.1 mm，但它在 4 kg 下的验证误差会继续变大；柔顺模型把训练残差压到 0.075 mm，并在未参与标定的 2 kg 负载下保持 0.103 mm。

## 补偿：从目标位姿到关节指令

标定结果怎么用回去？自研控制器可以直接把标定模型放进逆解：

$$
\mathbf q^{*}
=
\arg\min_{\mathbf q}
\left\|
\mathrm{FK}_{\mathrm{cal}}\!\left(\mathbf q + \mathrm{diag}(\boldsymbol\tau(\mathbf q;m))\,\boldsymbol\beta\right)
-
\mathbf p_d
\right\|^2 .
$$

商用控制器通常不开放模型参数，这时用**指令位姿偏置**迭代：保持控制器内部的标称逆解，只改下发目标，

$$
\mathbf p_{\mathrm{cmd}}
\leftarrow
\mathbf p_{\mathrm{cmd}}
+
\left(
\mathbf p_d - \mathrm{FK}_{\mathrm{cal}}\!\left(\mathrm{IK}_{\mathrm{nom}}(\mathbf p_{\mathrm{cmd}})\right)
\right),
$$

迭代到残差收敛。两种做法在标定模型准确时等价；本项目用前者（模型更新），因为仿真的控制器是我们自己写的。页面底部的“边界”会说明这对应的是哪一类工程场景。

验证位形与标定位形完全独立。每个验证位形先生成一个物理可达的目标位姿，再让三种模型分别做逆解，最后把关节指令作用到真值模型上（该模型与 MuJoCo 场景由同一条 MDH 链生成，FK 交叉校验误差 < 1e-9 m），比较实际 TCP 与目标 TCP。

| 方法 | 0 kg RMS / max | 2 kg（未标定）RMS / max | 4 kg RMS / max | 姿态 RMS（0 kg） |
| --- | ---: | ---: | ---: | ---: |
| 名义模型 | 2.139 / 4.478 mm | 2.170 / 4.502 mm | 2.204 / 4.599 mm | 0.366° |
| 刚性几何标定 | 0.421 / 0.746 mm | 0.393 / 0.647 mm | 0.478 / 0.928 mm | 0.068° |
| 几何 + 柔顺 | **0.098 / 0.192 mm** | **0.103 / 0.273 mm** | **0.077 / 0.181 mm** | **0.017°** |

![独立验证位置误差 CDF 与各负载 RMS](/assets/img/projects/absolute-accuracy-calibration/validation-error.webp)

_左：2 kg 未标定负载下的位置误差 CDF；右：三种方法在 0/2/4 kg 下的位置 RMS。2 kg 是未参与标定的负载，用来检验柔顺模型的外推，而不是只看训练负载。_

几个直接读出来的结论：

- **几何标定拿走大头**：2.139 → 0.421 mm，降幅约 80%。这和“几何误差占 80–90%”的工程经验一致。
- **柔顺项拿走剩下的大部分**：0.421 → 0.098 mm，再降 76.7%；相对名义模型的总降幅 95.4%。
- **负载外推成立**：2 kg 没参与标定，误差 0.103 mm；4 kg 标定负载 0.077 mm。4 kg 反而更低是噪声与位形统计的结果，不应解读为“负载越大越准”。
- **姿态误差同步下降**：0.366° → 0.068° → 0.017°。柔顺项对姿态的改善没有位置那么夸张，但方向一致。

残余的 0.1 mm 地板由几项叠成：跟踪仪约 28 µm 的单点噪声、每次访问 0.006° 的关节重复性、未建模的关节 6 柔顺、以及 3 个粗大误差点经过 Huber 加权后的剩余影响。它不是“算法还能再压一个数量级”的信号；要继续往下走，得加关节刚度模型、热模型或更高精度的测量，而不是继续调几何参数。

## 边界与局限

- **仿真，不是实机**：0.098 mm 是模型残差，不是计量结果。真机标定后的绝对精度通常在 0.1–0.5 mm；ABB 2005 版 Absolute Accuracy 资料给出的典型平均是 0.30–0.75 mm，ABB 新一代 GoFa Ultra Accuracy 标称 0.1 mm 绝对定位。这些数字来自厂商/公开资料，随机器人、负载、位形与温度变化，不能直接和本页数字横向比较。
- **刚体 + 集总柔顺**：没有谐波减速器扭转动力学、齿隙、摩擦、热漂移、编码器非线性与量化。控制器侧关节角按理想编码器读取；关节柔顺按准静态弹簧处理，不是完整的串联弹性关节模型。
- **K1/K6 不可辨识**：竖直轴与工具轴在重力载荷下没有力矩，本实验不辨识；K6 的残余柔顺计入 0.1 mm 地板。
- **基座/跟踪仪/靶标板视为已标定**：没有把基座变换、靶标板几何、TCP 或手眼关系并入辨识；这些在实际标定里都是误差源。
- **单一载荷位置**：4 kg 载荷放在工具轴线上；没有改变质心位置或做多负载组合。2 kg 是未参与标定的外推检验，不是独立的“未知负载”分布。
- **不是 ISO 9283 性能测试**：验证是 20 个独立位形、每点一次访问；ISO 9283 的 AP/RP 用 5 个位姿 × 30 次循环，测的是位姿准确度与重复性，不是参数辨识。本页没有做 30 次循环的重复性测试，20 个验证位形的统计置信度也远低于文献里 200–1000 个独立位形的做法。
- **单一种子、单一场景**：所有数字来自一组固定种子，不是跨种子/跨机器人统计；用于机制对照与可复现性，不代表性能分布。
- **真值已知是仿真的特权**：参数恢复图只能说明算法在该模型上能收敛，不能证明实机可达同样精度；因此本页主要报告独立位形残差，而不是“24 个参数恢复得多准”。
- **MDH 规范自由度**：22/24 的可辨识秩是这组测量与这台臂的结果；换测量方式（6D 跟踪、更多靶标、不同位形）会改变秩与条件数。Hayati 参数是工业上处理平行轴的常用替代，本项目没有实现它，而是把规范自由度显式暴露出来。
- **位形选择不是完整的可观测性研究**：40 个位形按 D-最优贪心从 500 个候选中选出；没有比较 O1/O2/O3 等不同指标，也没有做“位形数量 vs 验证误差”的消融。

## 复现

在仓库根目录：

```bash
pip install -r scripts/requirements.txt

# 只复算指标与 CSV（不渲染）
python3 scripts/generate_calibration_showcase.py --simulate-only

# 完整生成视频、封面和结果图
MUJOCO_GL=egl python3 scripts/generate_calibration_showcase.py
```

脚本使用固定种子；`metrics.json` 记录生成脚本的 SHA256、参数种子、测量种子和验证种子。修改脚本后需要重新生成，否则 `npm test` 里的 SHA 校验会失败。数值回归可用：

```bash
python3 scripts/verify_simulations.py
```

数据文件：

- `metrics.json`：名义/真值参数、可辨识秩与奇异值、刚度真值与辨识值、三种方法的逐负载统计、生成脚本指纹；
- `calibration-poses.csv`：80 组标定测量（40 位形 × 2 负载）的关节角、三个靶标测量值与两种模型的预测值；
- `validation.csv`：60 行（20 位形 × 3 负载）的三种方法位置/姿态误差；
- `parameters.csv`：24 个 MDH 参数的名义/真值/两种拟合值（注意规范自由度，单参数不可逐项当真）；
- `compliance.csv`：K1–K6 的真值、辨识值与是否可辨识；
- `singular-values.csv`：缩放标定雅可比的 24 个奇异值。

视频节选了 0 / 2 / 4 kg 三种负载下共 9 个代表性独立验证位形的标定前后并排同步对比；完整 20 个位形的数字在 `validation.csv` 与 `metrics.json`。

## 参考

- S. A. Hayati. *Robot Arm Geometric Link Parameter Estimation*. CDC 1983. [doi:10.1109/CDC.1983.269783](https://doi.org/10.1109/CDC.1983.269783)
- B. W. Mooring, Z. S. Roth, M. R. Driels. *Fundamentals of Manipulator Calibration*. Wiley, 1991.
- ISO 9283:1998, *Manipulating industrial robots — Performance criteria and related test methods*. [iso.org/standard/22244.html](https://www.iso.org/standard/22244.html)
- ABB. *Absolute Accuracy*（控制器侧标定选项与典型生产数据）. [PDF](https://library.e.abb.com/public/0f879113235a0e1dc1257b130056d133/Absolute%20Accuracy%20EN_R4%20US%2002_05.pdf)
- ABB. *Ultra Accuracy for GoFa cobots*（0.1 mm 绝对定位、0.02 mm 重复性）. [ABB](https://new.abb.com/news/detail/119455/abb-launches-groundbreaking-ultra-accuracy-for-gofa-cobots)
- Hexagon. *Leica Absolute Tracker AT960*（15 µm + 6 µm/m 指标）. [产品页](https://qa.nexus.hexagon.com/home/product/laser-trackers-at960/)
- IMEKO. *Laser tracker measurement noise model*（距离相关方差）. [PDF](https://www.imeko.info/publications/wc-2015/IMEKO-WC-2015-TC21-390.pdf)
- *serial_robots_datasets*：UR5 + GTS3800 激光跟踪仪标定数据与补偿结果（2.566 → 0.155 mm）. [GitHub](https://github.com/pauljac7700/serial_robots_datasets)
- C. Dumas et al. *Joint stiffness identification of six-revolute industrial serial robots*. Robotics and Computer-Integrated Manufacturing, 2011. [doi:10.1016/j.rcim.2011.02.003](https://doi.org/10.1016/j.rcim.2011.02.003)
- *Joint compliance and payload deflection of a 6-DOF industrial robot*（6 kg 载荷约 1.3 mm；刚度模型 4.699 → 0.091 mm）. [doi:10.1177/1687814015590289](https://doi.org/10.1177/1687814015590289)
- FANUC. *iRCalibration Signature*（激光跟踪仪 + 靶标，按标定类型给出最少/推荐位形数）. [产品页](https://www.fanucamerica.com/products/software/robot/ircalibration-signature)
- 本页配套笔记：[机械臂标定：重复精度很好，绝对精度为什么差二十倍](/posts/机械臂标定/)；相关项目：[机器人动力学建模与参数辨识](/projects/robot-model/)、[机械臂逆运动学](/projects/inverse-kinematics/)。
