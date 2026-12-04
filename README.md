# jiangshangjiu.github.io

孔乙己的个人博客，基于 [Astro](https://astro.build/) 与 [Chirping Astro](https://github.com/kannansuresh/chirping-astro) 主题搭建，托管于 GitHub Pages。

在线地址：<https://jiangshangjiu.github.io>

> 本站原先由 Jekyll + [Chirpy](https://github.com/cotes2020/jekyll-theme-chirpy) 驱动，
> 现已整体迁移到 Astro。所有文章 URL 与迁移前完全一致。

## 内容

- **成果展示**（`/projects/`）：重点展示机器人动力学建模与参数辨识（开源）、基于能量罐的机械臂柔顺控制（Franka 实机）、机械臂逆运动学（开源），以及双臂约束 QP/HQP 对照、接触力控消融复现、VLA 桥接执行层评测、绝对精度标定仿真、开源的 EmbodiedAgent 双臂自主技能生成与移动双臂 TAMP 系统与两段工作实录；列表可按证据类型与公开源码筛选
- **简历**（`/cv/`）：教育、工作经历、技能矩阵与代表成果的汇总页，不维护单独 PDF，浏览器「打印 → 另存为 PDF」即可；数据集中在 `src/data/cv.ts`
- **论文研究**（`/research/`）：聚焦上半身操作与控制的经典选读、论文雷达（每周六自动生成草稿 PR，人工筛选后不定期发布）与全文精读
- **机器人技术博客**：运动规划（RRT、Ruckig、TOPP-RA、MAPF）、运动学与动力学（DH、雅可比、逆运动学、拉格朗日、参数辨识）、标定、状态估计（KF/EKF/ESKF）、电机控制（FOC）、伺服整定与共振抑制、力控（阻抗/导纳）、双臂协同、视觉伺服、碰撞检测、实时系统（PREEMPT_RT、EtherCAT）与 ROS 2
- **具身智能**：VLA 模型（π 系列）、模仿学习（ACT、Diffusion Policy）、足式 RL 与 sim-to-real、数据获取演进
- **编程语言**：C++ 基础、并发编程、内存模型与无锁编程

## 本地预览

需要 Node.js 22.12 及以上（仓库根目录的 `.nvmrc` 指定了 22）。

```bash
npm ci
npm run dev
# 浏览器打开 http://localhost:4321
```

常用命令：

| 命令                | 说明                                     |
| ------------------- | ---------------------------------------- |
| `npm run dev`       | 启动开发服务器（热更新）                 |
| `npm run build`     | 构建到 `dist/`，并生成 Pagefind 搜索索引 |
| `npm run preview`   | 本地预览构建产物                         |
| `npm run typecheck` | 类型检查（`astro check`）                |
| `npm test`          | 运行单元测试与内容一致性校验             |
| `npm run lint`      | ESLint 检查                              |
| `npm run format`    | 用 Prettier 格式化代码                   |

站点配置集中在 `src/config.ts`（站点标题、副标题、导航、社交链接、Giscus、首页 profile）。环境变量均为可选，见 `.env.example`。

## 写作约定

- 文章放在 `src/content/posts/zh/<标题>.md`，front matter 需包含 `title`、`description`、`pubDate`、`categories`、`tags`；
- 数学公式与流程图分别通过 `math: true`、`mermaid: true` 开启；
- 文件名即 URL：`src/content/posts/zh/卡尔曼滤波原理解析.md` → `/posts/卡尔曼滤波原理解析/`。集合使用了 `generateId: preserveFilename`，**大小写与中文字符都会原样保留**，以保证 Giscus 讨论和外部链接不失效；
- 成果条目放在 `src/content/projects/<slug>.md`，通过 `evidence`（`hardware` / `simulation` / `work-recording`）标注证据类型，通过 `featured: true` 标记首页代表作；
- 配图统一放在 `public/assets/img/<文章主题>/` 目录下。

> **注意**：`src/content/` 已被 `.prettierignore` 排除。Prettier 的 Markdown 格式化会把 `*`、`_` 当作强调标记，从而改坏正文里的 LaTeX。请勿对 `src/content/` 运行 `npm run format`。

## 维护、媒体生成与实验复现

成果视频转码、Python 仿真依赖（`scripts/requirements.txt`）、IK 与双臂素材同步、以及自包含 MuJoCo 消融/桥接脚本的详细运行说明，统一整理在 [docs/maintenance.md](docs/maintenance.md)。

## 部署

推送到 `main` 分支后，由 GitHub Actions（`.github/workflows/deploy.yml`）自动构建并发布。Pull Request 会先经过 `.github/workflows/ci.yml` 的 lint / format / typecheck / test / build 检查。
