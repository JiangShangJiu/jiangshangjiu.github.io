# 站点维护与素材生成手册

> 本文档面向站点维护者，记录成果页视频转码、实验脚本复现、Jekyll 迁移脚本及一致性检查流程。
> 访客与常规写作规范请见根目录 [README.md](../README.md)。

## 1. 成果页媒体约定与转码

成果正文使用普通 Markdown（`src/content/projects/*.md`），支持 `math: true`（KaTeX）和 `mermaid: true`（按需动态加载）。

正文视频使用原生 `<figure class="video-embed my-6">` 嵌入；首页卡片及成果列表动态预览在 frontmatter 中通过 `featureVideo` 与 `previewVideos` 配置。

演示视频与封面由 `scripts/prepare_project_media.sh` 从原始素材转码生成（540p H.264，24fps；单文件控制在 100MB 以内，以适配 GitHub Pages）：

```bash
scripts/prepare_project_media.sh          # 只生成缺失的文件
scripts/prepare_project_media.sh --force  # 全部重新生成
MEDIA_SRC=/path/to/media scripts/prepare_project_media.sh
```

- **不要使用 GIF**：实测 8 秒片段 MP4 约 0.9MB，而 GIF 常达 4~9MB；使用 `<video muted loop playsinline>` 配合可见区按需播放即可兼顾体验与流量。
- 短片截取位置由脚本里的 `make_loop <源> <slug> loop <起始秒> <时长>` 决定。

## 2. Python 仿真依赖环境

本仓库下所有物理仿真与打包脚本共享同一套科学计算与渲染依赖，版本锁定在 [requirements.txt](../scripts/requirements.txt)：

```bash
pip install -r scripts/requirements.txt
```

- 系统需额外具备 `ffmpeg` 与 `Noto Sans CJK` 字体（`/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`）。
- Linux 无窗口环境默认使用 `MUJOCO_GL=egl`。若 Conda 的 C++ 运行库与系统 Mesa 冲突，可在渲染命令前加：
  `LD_PRELOAD=/usr/lib/x86_64-linux-gnu/libstdc++.so.6`

## 3. 各成果模块复现与同步

### 3.1 逆运动学（IK）展示同步

IK 项目的正文、动画和实验数据维护在 [IK 仓库](https://github.com/JiangShangJiu/ik) 的 `docs/homepage/`。在本站根目录同步：

```bash
python3 scripts/sync_ik_showcase_media.py --repo ../ik
npm run build
```

脚本先校验完整资源集，再原样复制项目 Markdown 与 37 项 WebP、MP4、JSON，并清理 IK 专用目录内无引用的旧资源。注意由于脚本会整文件覆盖 `src/content/projects/inverse-kinematics.md`，同步后请确认保留其中的 `featured: true` 与 `evidence: "hardware"` 字段（或在上游 `../ik/docs/homepage/` 源文件中同步维护）。

### 3.2 双臂约束控制演示（Kinova 运动学 + R1 动力学）

发布素材与日志位于 `public/assets/{videos,img/projects,data}/dual-arm-constraints/`：

1. 生成 Kinova 双七轴 QP 运动学对照（模型只读引用本地目录，不复制到站点）：

```bash
python3 scripts/generate_dual_arm_showcase.py --model-root ../dual_arm/models/kinova_gen3
```

加 `--simulate-only --output-root /tmp/dual-arm-check` 可仅复算指标与 CSV。

2. 运行 R1 动力学实验（在 `dual_compliance` 工程根目录）：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src MUJOCO_GL=egl python -m dual_compliance.demo \
  --scope dual --controller admittance --scenario track --profile showcase \
  --duration 8 --camera close --render --output /tmp/dual-r1-physical
```

3. 回本站打包校验：

```bash
python3 scripts/sync_dual_arm_dynamics.py --repo ../dual_compliance --artifacts /tmp/dual-r1-physical
npm run build
```

> 注：若后续重新运行双臂生成/打包脚本，建议在脚本的 `csv.writer(...)` 中补充 `lineterminator="\n"` 以消除 CRLF 换行；当前为保持 `metrics.json` / `r1-provenance.json` 中既有的脚本 SHA256 指纹一致，暂保留原脚本字节不变。

### 3.3 自包含物理仿真（力控消融 + VLA 桥接执行层）

这两个模块不依赖外部模型目录，可直接在仓库根目录一键运行并生成 MP4、WebP 封面、200 Hz / 100 Hz LF 换行 CSV 及 `metrics.json`：

```bash
# 接触力控同控制律消融对照（1 kHz MuJoCo 闭环）
python3 scripts/generate_contact_failure_showcase.py

# VLA 动作块桥接执行层故障注入评测（5 Hz 策略替身 -> 500 Hz 力矩伺服）
python3 scripts/generate_vla_bridge_showcase.py
```

两个脚本均支持 `--simulate-only --output-root /tmp/sim-check`。修改上述两个脚本后，应同步运行数值回归校验确保 `metrics.json` 一致：

```bash
python3 scripts/verify_simulations.py
```

## 4. Jekyll 迁移与标签规范化脚本

从 Jekyll 迁移时使用的辅助脚本保留在 `scripts/`：

```bash
# Jekyll 的 _posts / _projects 目录 -> Astro content collections
python3 scripts/jekyll_to_astro.py posts    --source <jekyll>/_posts
python3 scripts/jekyll_to_astro.py projects --source <jekyll>/_projects

# 校验并规范化文章标签（--check 只检查，--apply 写入）
python3 scripts/normalize_tags.py --check
```

## 5. 全站质量校验

```bash
npm run typecheck   # Astro / TypeScript 类型检查
npm test            # 单元测试 + 成果资产/内部链接/SHA256 指纹/CSV 换行一致性校验
npm run lint        # ESLint (--max-warnings=0)
npm run build       # 构建 dist/ 并生成 Pagefind 搜索索引
```
