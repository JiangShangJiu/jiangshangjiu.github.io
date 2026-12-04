/**
 * 简历页数据（`/cv/`）。
 *
 * 这里只收录站内已经公开、可以核实的经历与技能：教育背景来自学位论文
 * 周期，工作经历来自两个成果页的自述，技能来自已发布的文章与项目。
 *
 * 需要补充的信息（公司名称、起止时间、学位论文题目等）直接填到对应字段
 * 即可；`org` 留空时不会渲染，`period` 留空时时间列会留白（不会出现
 * 「待补充」之类的占位符）。
 *
 * 代表成果按 slug 从 `src/content/projects/` 自动读取，改那边即可同步。
 */

import { CONTACT_EMAIL, PROFILE, REPO, SITE } from '../config';

export interface CvEducation {
  school: string;
  degree: string;
  period: string;
  detail?: string;
}

export interface CvExperience {
  /** 公司 / 实验室；留空则只显示岗位与说明。 */
  org?: string;
  role: string;
  /** 起止时间；留空则不渲染时间列。 */
  period?: string;
  /** 这段经历里我实际负责什么。 */
  summary: string;
  highlights: string[];
}

export interface CvSkillGroup {
  group: string;
  items: string[];
}

export const CV = {
  /** 简历信息最后核对时间（YYYY-MM）。 */
  updated: '2026-12',
  headline: PROFILE.role,
  summary: PROFILE.lead,
  location: '广东 · 深圳',
  email: CONTACT_EMAIL,
  github: SITE.author.url,
  site: SITE.url,
  siteRepo: REPO.url,

  education: [
    {
      school: '广东工业大学',
      degree: '硕士研究生',
      period: '2021 – 2024',
      detail: '硕士学位论文：基于能量罐的机械臂柔顺控制（2024.05 答辩）',
    },
  ] satisfies CvEducation[],

  experience: [
    {
      role: 'VLA 真机操作与问题定位',
      period: '第一份工作',
      summary:
        '围绕「视觉—语言—动作」策略做真机推理、验证与故障定位，覆盖 VLA 与模仿学习（ACT / Diffusion Policy）方向；保留并整理了当时的真机演示录像。',
      highlights: ['VLA 策略真机验证', '推理链路与问题定位', '模仿学习数据与策略'],
    },
    {
      role: '机械臂与多机器人运动规划',
      period: '第二份工作',
      summary:
        '负责机械臂 / 多机器人运动规划：采样式规划、轨迹优化与时间最优路径参数化，并在仿真与真机上做执行验证。',
      highlights: ['采样式规划（RRT 家族）', '轨迹优化与时间参数化', '仿真 / 真机执行验证'],
    },
  ] as CvExperience[],

  skills: [
    {
      group: '机器人算法',
      items: [
        '运动学 / 逆运动学（解析 + 数值）',
        '动力学建模与参数辨识',
        '阻抗 / 导纳 / 力位混合控制',
        '能量罐无源控制',
        '双臂约束 QP / HQP',
        '运动规划（RRT 家族 / Ruckig / TOPP-RA / MAPF）',
        '手眼标定与运动学标定',
        '视觉伺服',
        '状态估计（KF / EKF / ESKF）',
        '无传感器碰撞检测',
      ],
    },
    {
      group: '系统工程',
      items: [
        '实时 Linux（PREEMPT_RT）',
        'EtherCAT / CiA402',
        'ROS / ROS 2 实时性',
        'C++ 并发与无锁编程',
        '1 kHz 控制环与实时线程设计',
      ],
    },
    {
      group: '仿真与工具',
      items: [
        'MuJoCo',
        'Python（NumPy / SciPy / SymPy）',
        'C++ / CMake',
        'Git / GitHub Actions',
        'Astro / TypeScript（本站）',
      ],
    },
  ] satisfies CvSkillGroup[],

  /** 代表成果：按 slug 引用 `src/content/projects/`。 */
  selectedProjectSlugs: ['robot-model', 'energy-tank-compliant-control', 'inverse-kinematics'],

  openSource: [
    {
      name: 'robot_model',
      url: 'https://github.com/JiangShangJiu/robot_model',
      description: '动力学建模、激励轨迹与基参数辨识，含 Franka 独立验证。',
    },
    {
      name: 'ik',
      url: 'https://github.com/JiangShangJiu/ik',
      description: 'UR5e / Lite 6 / iiwa 14 / Panda 的逆运动学求解与可视化复现。',
    },
    {
      name: 'EmbodiedAgent',
      url: 'https://github.com/JiangShangJiu/EmbodiedAgent',
      description:
        'MuJoCo 双臂自主技能生成（DSL v2 + L0–L3 验证）与 17-DOF 移动双臂统一 PDDLStream TAMP 系统。',
    },
  ],
};
