# 个人展示站改进建议

> 基于提交 `c178eb5`（2026-11-28）整理，按优先级排列，供后续逐项实现。
> 每条尽量给出「问题 → 证据 → 建议」，可以直接拆成 issue。

---

## P0：已上线内容中需要先修正的问题

> [!WARNING]
> 本节大部分问题出自 2026-11-28 会话中 AI 助手写入、并已推送上线的内容。
> 它们涉及**实验结论归因**和**你本人工作经历的描述**，建议在做其他改进之前先处理。

### 0.1 力控失败复现页：改进效果归因于能量罐，但能量罐在实验中没有起作用

- **证据**：[metrics.json](../public/assets/data/contact-failure-replay/metrics.json) 中改进组
  `peak_tank_energy_j = 0.32`（等于初始储能，从未增加），`min_valve_gain = 1.0`（阀门从未限流）。
  也就是说，能量罐在整个 8 s 内没有约束过任何一次输出。
- 基线与改进组之间同时改了至少四处：
  1. 去掉了按标称水平高度计算的位置刚度项（基线 780 N/m，正是它与 3.5° 斜面互相顶撞）；
  2. 代数比例延时力反馈改成了低通后的积分调节；
  3. 法向阻尼 4 → 22 N·s/m；
  4. 积分增益与限幅不同。
     稳定性来自这些控制律改动，页面却写成「障碍函数能量罐无源调制」带来的 −99.8%。
- 场景参数是被反复调整到「基线失稳、改进稳定」为止的（工件位置 0.46 → 0.36 m、延迟 4 → 6 ms、
  接触 `solref` 多次修改），[脚本第 600 行](../scripts/generate_contact_failure_showcase.py) 还会在结果不符时直接报错退出。
- 「Bitwise 逐位一致」作为亮点价值有限：同一进程、同一种子、纯函数重跑，一致是必然的。

**建议**

- [ ] 做消融：同一控制律 ± 能量罐，两组只差这一项；
- [ ] 增加一个能让阀门真正动作的场景（例如在线刚度跳变、人为推挤），才能展示能量罐的作用；
- [ ] 若不做消融，就把结论改成「控制律重构（去除延时代数力直通 + 去除斜面位置刚度顶撞）」，并写明能量罐在该场景未触发；
- [ ] 删除第 600 行的结果断言，改为如实输出 verdict；
- [ ] 把「Bitwise」亮点换成更有信息量的指标（如判据触发时刻、失稳频率）。

### 0.2 VLA 桥接页：护栏侧使用了真值参考轨迹

- **证据**：[generate_vla_bridge_showcase.py](../scripts/generate_vla_bridge_showcase.py)
  - 第 277 行：拒绝异常块后，用 `nominal_curve(...)`（标称真值轨迹）填充替代动作；
  - 第 346 行：追赶阶段沿 `nominal_curve(safe_phase_s)` 前进。
    真实桥接层拿不到「正确轨迹」，只能保持、减速或基于最后一个合法块外推。
    因此页面上「有护栏侧偏峰值 3.4 mm」是偏乐观的结果。
- 「进度债」的定义里混入了 `spatial_lag / 0.16`（把空间偏差按 0.16 m/s 换算成时间），这个常数没有依据。
- 故障幅度在三处不一致：

  | 位置                                   | 块边界跳变                      | 速度突刺                        |
  | -------------------------------------- | ------------------------------- | ------------------------------- |
  | `metrics.json` / 脚本 `FAULT_SCHEDULE` | +75 mm                          | +120 mm                         |
  | 视频字幕 / 数据 README                 | +85 mm                          | —                               |
  | 成果页正文第 80 行                     | 约 95 mm                        | —                               |
  | 代码实际偏移                           | (35, 85, −45) mm，范数约 102 mm | (135, 95, 95) mm × 0.6~1.0 渐变 |

**建议**

- [ ] fallback 只允许使用：保持当前位置 / 最后一个合法块 / 基于当前状态的外推，禁止访问 `nominal_curve`；
- [ ] 进度债改成单一、可解释的定义（例如只用虚拟相位滞后 `t − safe_phase`）；
- [ ] 故障描述文字由代码中的实际偏移量自动生成，避免手写不一致；
- [ ] 修正后重跑，更新页面数字。

### 0.3 两页原有数字被替换，与仍保留的私有仓库链接对不上

- 修改前，这两页引用的是私有仓库 `artifacts/summary.md` 的结果：
  - 力控：基线 RMSE 30.1 N → 能量罐 0.08 N，峰值 114 N，1.52 s 收敛；
  - 桥接：侧偏 153 → 25 mm，峰值速度 1.69 → 0.78 m/s，进度债 2.75 s。
- 现在页面换成了本站新写的独立仿真数字，但按钮仍写着「原始多模块仓库（需权限）」。
  访客（或面试官）如果拿到私有仓库，会看到两套对不上的数字。

**建议**

- [ ] 先决定以哪套实验为准：恢复原数字，或两组实验并列展示并分别标注来源；
- [ ] 对应调整 `highlights` / `metrics` / 正文表格。

### 0.4 两篇工作录像页里有未经你确认的推测性描述

这些描述是 AI 根据视频截帧和通用经验写的，**不是你提供的信息**：

- [vla-robot-operation.md](../src/content/projects/vla-robot-operation.md)
  - 第 72 行「在无人工干预下」「俯视相机观测」——画面里能看到疑似主臂（leader arm），需要确认是策略自主执行还是遥操作采集；
  - 「轮式升降移动单臂平台」；
  - 「真机闭环链路与重点排查问题」三条是通用经验，不是你的实际经历。
- [motion-planning.md](../src/content/projects/motion-planning.md)
  - 「实验室自动化样品处理工站」「水平直线导轨滑台」「导轨扩展轴与手臂联合规划」「折线捷径平滑」「加加速度边界」全部为推测。

**建议**

- [ ] 逐句核对，只保留确实做过的；
- [ ] 换成你自己的描述和真实数字（节拍时间、成功率、部署频率、你负责的模块边界）；
- [ ] 注意前雇主的保密要求，必要时模糊化场景细节。

### 0.5 「我的角色」字段

- [contact-failure-replay.md](../src/content/projects/contact-failure-replay.md) 和
  [vla-control-bridge.md](../src/content/projects/vla-control-bridge.md) 第 12 行写的是「独立完成」，
  但当前公开的仿真脚本、视频和数据由 AI 在会话中生成。
- 是否这样表述由你决定；建议与实际情况一致（例如写明「AI 辅助实现」或只保留你设计的部分）。

---

## P1：内容与叙事

### 1.1 首页信息密度

- 现在首页是 8 张同等权重的大卡片，访客 30 秒内很难抓住重点。
- [ ] 在 hero 下加「一句话定位 + 3 个代表作」，其余成果折叠为紧凑卡片或只在 `/projects/` 展示。
- 代表作候选（证据最强的三项）：
  - 动力学建模与参数辨识（开源 + 独立验证轨迹量化）；
  - 能量罐柔顺控制（实机 Franka + 硕士论文）；
  - 逆运动学（开源 + 可视化 + 固定种子数据）。

### 1.2 标注证据类型

- 实机实验、仿真、工作录像现在混排，读者分不清哪些结论有实机支撑。
- [ ] 在 [content.config.ts](../src/content.config.ts) 的 `projects` schema 中增加字段，例如
      `evidence: 'hardware' | 'simulation' | 'work-recording'`；
- [ ] 卡片和详情页显示对应徽章。

### 1.3 统一成果页结构

- 建议所有成果页遵循：**问题 → 我的贡献 → 方法 → 结果（含基线对照）→ 边界 → 代码/复现**。
- 两篇工作录像页目前缺少「结果」部分，哪怕只有粗略数字也比没有强（前提是真实）。

### 1.4 代码可得性

- 三个仿真页的按钮指向 `cursor.com/codebase/...` 私有仓库，外部访客打不开。
- [ ] 发布一个精简的公开版本，或者去掉这些按钮；
- `robot_model` 和 `ik` 已经公开，这是很强的加分项，可以在首页强调。

### 1.5 简历与经历时间线

- 站内没有经历时间线和可下载的简历。
- [ ] 新增 `/cv/` 页：教育（硕士 2021–2024）、两段工作、技能矩阵、PDF 下载；
- [ ] [about.md](../src/content/pages/zh/about.md) 补充时间线，并链接到对应成果。

### 1.6 学位论文

- [ ] 能量罐页可以链接学位论文（知网/学校库）或答辩材料，增强可信度。

### 1.7 身份呈现

- 笔名「孔乙己」和长篇签名很有个人风格；求职或合作场景下，可以考虑在 about 页给出实名、LinkedIn 或 Google Scholar。由你决定。

### 1.8 英文版

- 站点已有 i18n 架构（`locales`），目前只启用了中文。
- [ ] 若有海外岗位或合作需求，可先做 about + 3 个代表作的英文摘要。

### 1.9 研究模块的节奏

- 「每周论文雷达」目前只有 `2026-w43` 一期，距今约 5 周未更新，且多数条目仍是 `ai-draft`。
- [ ] 要么恢复节奏（检查 weekly-radar workflow 是否在正常开 PR），要么把描述改成「不定期」；
- [ ] 优先审读已发布的 AI 草稿，把 `status` 推进到 `reviewed`。

---

## P2：工程与仓库

### 2.1 仓库体积

- 当前 `.git` 74 MB，`public/assets/videos` 41 MB，`public/assets/data` 34 MB。
- 每次重新生成 CSV / MP4 都会在历史里新增一份。
- [ ] CSV 降采样（例如 1 kHz → 100 Hz）或改为 gzip / parquet；
- [ ] 大文件考虑放到 GitHub Releases；若用 Git LFS，部署 workflow 的 `actions/checkout` 需要加 `lfs: true`。

### 2.2 CSV 换行符

- Python `csv` 默认写 `\r\n`，提交时出现 CRLF 警告。
- [ ] 各生成脚本的 `csv.writer(...)` 加 `lineterminator="\n"`。

### 2.3 Python 依赖与版本漂移

- 双臂实验用 Python 3.11.7 / MuJoCo 3.4.0（conda），力控和桥接用 Python 3.10.12 / MuJoCo 3.6.0（系统 Python）。
- [ ] 新增 `scripts/requirements.txt` 锁定版本，README 写明推荐环境。

### 2.4 仿真回归检查

- [ ] 新增 CI 任务，对自包含的两个脚本跑 `--simulate-only`，与已提交的 `metrics.json` 按容差比对，
      防止脚本改动后页面数字过期（双臂实验依赖外部模型目录，可暂不纳入）。

### 2.5 内容校验测试

- 目前 `npm test` 只有 11 个 slugify 用例。
- [ ] frontmatter 中所有 `/assets/...` 路径存在性检查；
- [ ] 构建后的站内链接可达检查（如 lychee）；
- [ ] 可选：页面 `highlights` 与对应 `metrics.json` 的数字一致性检查。

### 2.6 首页视频性能

- 首页多个 `autoplay loop` 视频同时加载，移动端流量和电量开销较大。
- [ ] 在 [ProjectMedia.astro](../src/components/ProjectMedia.astro) 中用 IntersectionObserver 只播放可见视频；
- [ ] 离屏视频 `preload="none"`；
- [ ] 尊重 `prefers-reduced-motion`。

### 2.7 构建警告

- 构建时有 Vite「chunk 大于 500 kB」警告，大概率来自 Mermaid。
- [ ] 确认 Mermaid 只在 `mermaid: true` 的页面加载，必要时改为动态 import。

### 2.8 可访问性与 SEO

- [ ] 视频补充文字说明或字幕；
- [ ] 增加 JSON-LD（`Person`、`CreativeWork`）结构化数据；
- [ ] 首页单独设计 OG 分享图。

### 2.9 README 拆分

- 现在 README 同时承担「站点介绍」和「维护手册」。
- [ ] 访客向内容留在 README，素材生成与同步流程移到 `docs/maintenance.md`。

### 2.10 访问统计（可选）

- [ ] 接入隐私友好的统计（Umami / GoatCounter），了解访客实际在看哪些页面。

---

## 建议执行顺序

1. **P0 全部**：0.4（工作经历描述）和 0.1（归因错误）最优先，它们直接影响可信度；
2. **1.1 + 1.2 + 1.4**：首页重点、证据徽章、代码可得性，投入小、效果明显；
3. **1.5 + 1.3**：简历页和统一成果页结构；
4. **2.2 + 2.3 + 2.5**：小改动，防止后续再出现数字与素材不一致；
5. 其余按需推进。

---

## 本轮实施记录（2026-11-28）

### 已完成落地

- **P0.1 力控消融重构（`contact-failure-replay`）**：重写 `scripts/generate_contact_failure_showcase.py`，使对照组（`baseline`）与实验组（`energy_tank`）严格共享同一 6-DOF MuJoCo 模型、斜面角（2.0°）、接触刚度突变与力控律（`Kp=1.75`、`Ki=8.5`、`Dz=28.0`），仅开关屏障能量罐阀门（实测主动限幅 `5978` 步、`min_valve_gain=0.000152`），重新生成视频、封面、200 Hz LF CSV 与 `metrics.json` 并重写对应成果页。
- **P0.2 VLA 桥接去 Oracle 与描述对齐（`vla-control-bridge`）**：重写 `scripts/generate_vla_bridge_showcase.py`，移除护栏控制律对理想基准轨迹 `nominal_curve` 的直接访问，改用仅基于已接收动作块时间索引的 `progress_debt_s` 调度滞后指标，并将故障幅度、包络边距与页面描述自动对齐；重新生成演示素材并重写对应成果页。
- **P0.3 私有仓库边界与死链清理**：明确区分本站公开可复现脚本与 `upper-body-sim-demos` 私有仓库边界，移除 `dual-arm-constraints` / `contact-failure-replay` / `vla-control-bridge` 中的 `cursor.com/codebase` 失效链接，替换为 GitHub 公开脚本链接。
- **P0.4 / P0.5 工作视频页回退与角色标注**：将 `vla-robot-operation.md`、`motion-planning.md` 恢复为保守表述；在 `contact-failure-replay.md` 与 `vla-control-bridge.md` 的 `role` 字段明确标注由作者定义问题、约束与指标并在 AI 辅助下完成仿真脚本实现。
- **P1 首页聚焦、证据徽章与研究节奏**：在 `src/content.config.ts` 中新增 `evidence`（`hardware` / `simulation` / `work-recording`）与 `featured` 字段；首页精简为 3 项代表性成果大图卡（`robot-model`、`energy-tank-compliant-control`、`inverse-kinematics`）+ 5 项紧凑专题卡片；为首页、`/projects/` 列表卡及成果详情页统一增加证据层级徽章与公开源码标识；将研究雷达更新口径统一调整为不定期更新（`不定期`）。
- **P2 工程规范、性能与结构化 SEO**：
  - 将自包含仿真 CSV 降采样（200 Hz / 100 Hz）并强制 LF（`\n`）换行，新增 `scripts/requirements.txt` 锁定 Python 依赖；双臂脚本保留既有字节以维持 `dual-arm-constraints` 的 SHA256 指纹一致，并在运维文档记录注意事项；
  - 新增 `scripts/verify_simulations.py` 与 `.github/workflows/verify-simulations.yml`，并扩展 `src/utils/content-integrity.test.ts` 校验 `/assets/`、站内链接、`evidence`/`featured` 约束、SHA256 与 CSV 换行；
  - `ProjectMedia.astro` 改用 `IntersectionObserver` + `preload="none"` + `prefers-reduced-motion` 按需播放；`Mermaid.astro` 改为按需动态 `import('mermaid')`；
  - 将全站默认分享图从上游遗留 `og-default.svg` 替换为定制品牌横幅 `src/assets/images/site/og-default.png`；为首页（`Person` + `WebSite`）、成果详情页（`CreativeWork`）与博客文章（`BlogPosting`）接入 JSON-LD 结构化数据；
  - 将视频转码与仿真复现手册从 `README.md` 拆分为 [docs/maintenance.md](./maintenance.md)。

### 暂不执行 / 待补充项

- **P0.4 工作实录具体硬件/场景细节**：待后续由本人核实真实项目边界后手动补充。
- **P1.5 独立简历页（`/cv/`）、英文核心页（P1.7）、身份头衔调整**：本轮按确认范围暂不引入。
- **P2.1 Git 历史媒体瘦身（LFS / Releases）**：需谨慎重写历史，暂保持现状；后续若视频继续增多再评估迁移。
- **P2.10 访问统计（Umami / GoatCounter）与 P1.3 成果正文模板统一重写**：留待后续按需推进。

---

## 本轮实施记录（2026-11-28）

### 已完成落地

- **P0.1 力控消融重构（`contact-failure-replay`）**：重写 `scripts/generate_contact_failure_showcase.py`，使对照组（`baseline`）与实验组（`energy_tank`）严格共享同一 6-DOF MuJoCo 模型、斜面角（2.0°）、接触刚度突变与力控律（`Kp=1.75`、`Ki=8.5`、`Dz=28.0`），仅开关屏障能量罐阀门（实测主动限幅 `5978` 步、`min_valve_gain=0.000152`），重新生成视频、封面、200 Hz LF CSV 与 `metrics.json` 并重写对应成果页。
- **P0.2 VLA 桥接去 Oracle 与描述对齐（`vla-control-bridge`）**：重写 `scripts/generate_vla_bridge_showcase.py`，移除护栏控制律对理想基准轨迹 `nominal_curve` 的直接访问，改用仅基于已接收动作块时间索引的 `progress_debt_s` 调度滞后指标，并将故障幅度、包络边距与页面描述自动对齐；重新生成演示素材并重写对应成果页。
- **P0.3 私有仓库边界与死链清理**：明确区分本站公开可复现脚本与 `upper-body-sim-demos` 私有仓库边界，移除 `dual-arm-constraints` / `contact-failure-replay` / `vla-control-bridge` 中的 `cursor.com/codebase` 失效链接，替换为 GitHub 公开脚本链接。
- **P0.4 / P0.5 工作视频页回退与角色标注**：将 `vla-robot-operation.md`、`motion-planning.md` 恢复为保守表述；在 `contact-failure-replay.md` 与 `vla-control-bridge.md` 的 `role` 字段明确标注由作者定义问题、约束与指标并在 AI 辅助下完成仿真脚本实现。
- **P1 首页聚焦、证据徽章与研究节奏**：在 `src/content.config.ts` 中新增 `evidence`（`hardware` / `simulation` / `work-recording`）与 `featured` 字段；首页精简为 3 项代表性成果大图卡（`robot-model`、`energy-tank-compliant-control`、`inverse-kinematics`）+ 5 项紧凑专题卡片；为首页、`/projects/` 列表卡及成果详情页统一增加证据层级徽章与公开源码标识；将研究雷达更新口径统一调整为不定期更新（`不定期`）。
- **P2 工程规范、性能与结构化 SEO**：
  - 将自包含仿真 CSV 降采样（200 Hz / 100 Hz）并强制 LF（`\n`）换行，新增 `scripts/requirements.txt` 锁定 Python 依赖；双臂脚本保留既有字节以维持 `dual-arm-constraints` 的 SHA256 指纹一致，并在运维文档记录注意事项；
  - 新增 `scripts/verify_simulations.py` 与 `.github/workflows/verify-simulations.yml`，并扩展 `src/utils/content-integrity.test.ts` 校验 `/assets/`、站内链接、`evidence`/`featured` 约束、SHA256 与 CSV 换行；
  - `ProjectMedia.astro` 改用 `IntersectionObserver` + `preload="none"` + `prefers-reduced-motion` 按需播放；`Mermaid.astro` 改为按需动态 `import('mermaid')`；
  - 将全站默认分享图从上游遗留 `og-default.svg` 替换为定制品牌横幅 `src/assets/images/site/og-default.png`；为首页（`Person` + `WebSite`）、成果详情页（`CreativeWork`）与博客文章（`BlogPosting`）接入 JSON-LD 结构化数据；
  - 将视频转码与仿真复现手册从 `README.md` 拆分为 [docs/maintenance.md](./maintenance.md)。

### 暂不执行 / 待补充项

- **P0.4 工作实录具体硬件/场景细节**：待后续由本人核实真实项目边界后手动补充。
- **P1.5 独立简历页（`/cv/`）、英文核心页（P1.7）、身份头衔调整**：本轮按确认范围暂不引入。
- **P2.1 Git 历史媒体瘦身（LFS / Releases）**：需谨慎重写历史，暂保持现状；后续若视频继续增多再评估迁移。
- **P2.10 访问统计（Umami / GoatCounter）与 P1.3 成果正文模板统一重写**：留待后续按需推进。
