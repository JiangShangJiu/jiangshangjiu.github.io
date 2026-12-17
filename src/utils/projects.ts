/**
 * Project ("成果") helpers.
 *
 * Projects are a custom collection that is not part of the upstream theme.
 * They are filesystem-routed at `/projects/<filename>/` and are written in
 * Chinese only, so unlike posts they are not split per locale.
 */

import { getCollection, type CollectionEntry } from 'astro:content';

import type { Locale } from '../config';
import { localizedPath } from '../i18n/utils';

export type Project = CollectionEntry<'projects'>;
export type ProjectEvidence = Project['data']['evidence'];
export type ProjectCategory = Project['data']['category'];
export type ProjectOutcome = Project['data']['outcomes'][number];

export const EVIDENCE_META: Record<
  ProjectEvidence,
  { label: string; labelEn: string; icon: string; tone: 'hardware' | 'simulation' | 'recording' }
> = {
  hardware: {
    label: '实机实验',
    labelEn: 'Real Robot',
    icon: 'lucide:cpu',
    tone: 'hardware',
  },
  simulation: {
    label: '仿真验证',
    labelEn: 'Simulation',
    icon: 'lucide:flask-conical',
    tone: 'simulation',
  },
  'work-recording': {
    label: '工作实录',
    labelEn: 'Work Recording',
    icon: 'lucide:video',
    tone: 'recording',
  },
};

export const PROJECT_CATEGORIES: readonly ProjectCategory[] = [
  'modeling-calibration',
  'kinematics-planning',
  'bimanual-compliant',
  'embodied-execution',
  'autonomous-systems',
] as const;

export const CATEGORY_META: Record<
  ProjectCategory,
  {
    zh: string;
    en: string;
    shortZh: string;
    shortEn: string;
    icon: string;
    descriptionZh: string;
    descriptionEn: string;
  }
> = {
  'modeling-calibration': {
    zh: 'Modeling & Calibration · 建模与标定',
    en: 'Modeling & Calibration',
    shortZh: '建模与精度标定',
    shortEn: 'Modeling & Calibration',
    icon: 'lucide:ruler',
    descriptionZh: '机器人动力学参数辨识、物理可行惯性恢复与几何/柔顺绝对精度标定。',
    descriptionEn:
      'Dynamic parameter identification, physically feasible inertia recovery, and kinematic/compliance calibration.',
  },
  'kinematics-planning': {
    zh: 'Kinematics & Motion Planning · 运动学与规划',
    en: 'Kinematics & Motion Planning',
    shortZh: '运动学与运动规划',
    shortEn: 'Kinematics & Planning',
    icon: 'lucide:route',
    descriptionZh: '闭式/数值逆运动学求解、采样式规划、轨迹优化与时间最优路径参数化。',
    descriptionEn:
      'Closed-form & numerical inverse kinematics, sampling-based planning, and kinodynamic time parameterization.',
  },
  'bimanual-compliant': {
    zh: 'Bimanual & Compliant Control · 双臂协同与柔顺控制',
    en: 'Bimanual & Compliant Control',
    shortZh: '双臂与柔顺控制',
    shortEn: 'Bimanual & Compliant',
    icon: 'lucide:git-merge',
    descriptionZh:
      '基于障碍函数能量罐的无源柔顺控制、接触失稳复现消融，以及双臂约束 QP/HQP 协调控制。',
    descriptionEn:
      'Barrier energy-tank passivity control, deterministic contact failure ablation, and dual-arm constrained QP/HQP.',
  },
  'embodied-execution': {
    zh: 'Embodied Intelligence & Execution · 具身策略与安全执行',
    en: 'Embodied Intelligence & Execution',
    shortZh: '具身智能与执行层',
    shortEn: 'Embodied & Execution',
    icon: 'lucide:shield-check',
    descriptionZh: 'VLA 真机操作与故障定位，以及高频伺服与低频策略之间的无真值先验桥接护栏执行层。',
    descriptionEn:
      'Real-robot VLA manipulation engineering and an oracle-free safety-guarded bridge between 5 Hz chunks and 500 Hz servo loops.',
  },
  'autonomous-systems': {
    zh: 'Autonomous Robotic Systems · 自主机器人系统',
    en: 'Autonomous Robotic Systems',
    shortZh: '自主机器人系统',
    shortEn: 'Autonomous Systems',
    icon: 'lucide:cpu',
    descriptionZh: '面向双臂桌面与全向移动双臂的自主技能诊断生成、L0–L3 验证与统一 TAMP 系统。',
    descriptionEn:
      'Autonomous bimanual skill synthesis with L0–L3 verification and unified 17-DOF mobile dual-arm TAMP.',
  },
};

export const OUTCOME_META: Record<
  ProjectOutcome,
  {
    zh: string;
    en: string;
    icon: string;
    tone: 'real' | 'sim' | 'source' | 'repro' | 'eng' | 'research';
  }
> = {
  'real-robot': {
    zh: 'Real Robot',
    en: 'Real Robot',
    icon: 'lucide:cpu',
    tone: 'real',
  },
  simulation: {
    zh: 'Simulation',
    en: 'Simulation',
    icon: 'lucide:flask-conical',
    tone: 'sim',
  },
  'open-source': {
    zh: 'Open Source',
    en: 'Open Source',
    icon: 'simple-icons:github',
    tone: 'source',
  },
  'algorithm-reproduction': {
    zh: 'Algorithm Reproduction',
    en: 'Algorithm Reproduction',
    icon: 'lucide:repeat',
    tone: 'repro',
  },
  'engineering-application': {
    zh: 'Engineering Application',
    en: 'Engineering Application',
    icon: 'lucide:wrench',
    tone: 'eng',
  },
  'original-research': {
    zh: 'Original Research',
    en: 'Original Research',
    icon: 'lucide:sparkles',
    tone: 'research',
  },
};

/** Whether a project provides a public GitHub source link. */
export function hasPublicSource(project: Project): boolean {
  return project.data.buttons.some(
    (btn) => btn.external && btn.url.startsWith('https://github.com/'),
  );
}

/** Return the primary external GitHub source URL for a project, if present. */
export function getGithubRepoUrl(project: Project): string | undefined {
  return project.data.buttons.find(
    (btn) => btn.external && btn.url.startsWith('https://github.com/'),
  )?.url;
}

/** Group projects by the five portfolio technical categories in canonical order. */
export function groupProjectsByCategory(projects: Project[]) {
  return PROJECT_CATEGORIES.map((category) => ({
    category,
    meta: CATEGORY_META[category],
    projects: projects.filter((project) => project.data.category === category),
  })).filter((group) => group.projects.length > 0);
}

/** All published projects, sorted by `order` then title. */
export async function getProjects(): Promise<Project[]> {
  const all = await getCollection('projects', (entry) => {
    if (import.meta.env.PROD && entry.data.draft) return false;
    return true;
  });
  return all.sort(
    (a, b) => a.data.order - b.data.order || a.data.title.localeCompare(b.data.title, 'zh-CN'),
  );
}

/** URL slug for a project: its filename without the extension. */
export function projectSlug(entry: Project): string {
  return entry.id.replace(/\.(md|mdx)$/i, '');
}

/** Localized URL path for a project detail page. */
export function projectPath(entry: Project, locale: Locale): string {
  return localizedPath(`/projects/${projectSlug(entry)}/`, locale);
}

/** Localized URL path for the projects index. */
export function projectsIndexPath(locale: Locale): string {
  return localizedPath('/projects/', locale);
}

/** Localized URL path for the blog index. */
export function blogIndexPath(locale: Locale): string {
  return localizedPath('/blog/', locale);
}
